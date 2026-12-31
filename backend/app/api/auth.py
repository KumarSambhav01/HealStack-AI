from typing import Optional

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Request,
    Response
)
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.database import get_db
from backend.app.core.security import (
    SESSION_COOKIE,
    check_origin,
    client_address,
    email_limiter,
    require_user,
    sign_in_limiter
)
from backend.app.models.user import User
from backend.app.services.alert_service import DeliveryError, deliver
from backend.app.services.auth_service import (
    SESSION_LIFETIME,
    Letter,
    confirm_sign_up,
    request_reset,
    request_sign_up,
    reset_password,
    sign_in,
    sign_out,
    sign_up_is_open
)

router = APIRouter(
    prefix="/api/v1/auth",
    tags=["Login"]
)


class SignInRequest(BaseModel):
    username: str = Field(min_length=1, max_length=254)
    # The limit keeps huge passwords from wasting time in scrypt.
    password: str = Field(min_length=1, max_length=200)


class UserResponse(BaseModel):
    username: str
    is_admin: bool
    # Whether there are pages about the computer HealStack runs on
    monitors_server: bool


def set_session_cookie(response: Response, token: str):
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(SESSION_LIFETIME.total_seconds()),
        httponly=True,
        samesite="lax",
        # Over HTTPS the browser must never send it unencrypted.
        secure=settings.COOKIE_SECURE
    )


@router.post("/login", status_code=204)
def login(
    details: SignInRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db)
):
    check_origin(request)

    address = client_address(request)
    sign_in_limiter.check(address)

    token = sign_in(db, details.username, details.password)

    if token is None:
        sign_in_limiter.count(address)
        raise HTTPException(
            status_code=401,
            detail="The user name or password is wrong"
        )

    set_session_cookie(response, token)


@router.post("/logout", status_code=204)
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db)
):
    check_origin(request)
    sign_out(db, request.cookies.get(SESSION_COOKIE, ""))
    response.delete_cookie(SESSION_COOKIE)


@router.get("/me", response_model=UserResponse)
def me(user: User = Depends(require_user)):
    return {
        "username": user.username,
        "is_admin": user.is_admin,
        "monitors_server": settings.MONITOR_THIS_SERVER
    }


# Signing up and forgotten passwords


class Options(BaseModel):
    sign_up_open: bool
    contact_email: str
    backends_per_user: int


class SignUpRequest(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=200)


class EmailRequest(BaseModel):
    email: str = Field(max_length=254)


class TokenRequest(BaseModel):
    token: str = Field(max_length=100)


class ResetRequest(TokenRequest):
    password: str = Field(max_length=200)


class ConfirmedResponse(BaseModel):
    email: str


EXPIRED = "This link has expired or was already used"


def _send_letter(letter: Letter):
    recipient, subject, body = letter

    if not settings.SMTP_HOST:
        # Only while trying things out: see sign_up_is_open
        print(f"[EMAIL] To {recipient}: {subject}\n{body}\n[END OF EMAIL]")
        return

    try:
        deliver("EMAIL", subject, body, recipient)
    except DeliveryError as e:
        print(f"[EMAIL ERROR] {e}")


def _check_form(request: Request):
    check_origin(request)
    email_limiter.check_and_count(client_address(request))


def _send_later(tasks: BackgroundTasks, letter: Optional[Letter]):
    """
    After the answer, so that its speed does not reveal whether there was
    anything to send.
    """
    if letter:
        tasks.add_task(_send_letter, letter)


@router.get("/options", response_model=Options)
def options():
    return {
        "sign_up_open": sign_up_is_open(),
        "contact_email": settings.CONTACT_EMAIL,
        "backends_per_user": settings.MAX_BACKENDS_PER_USER
    }


@router.post("/sign-up", status_code=202)
def sign_up(
    details: SignUpRequest,
    request: Request,
    tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    if not sign_up_is_open():
        raise HTTPException(status_code=403, detail="Sign-up is closed")

    _check_form(request)

    try:
        letter = request_sign_up(db, details.email, details.password)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    _send_later(tasks, letter)


@router.post("/confirm", response_model=ConfirmedResponse)
def confirm(
    details: TokenRequest, request: Request, db: Session = Depends(get_db)
):
    check_origin(request)
    email = confirm_sign_up(db, details.token)

    if email is None:
        raise HTTPException(status_code=410, detail=EXPIRED)
    return {"email": email}


@router.post("/forgot", status_code=202)
def forgot(
    details: EmailRequest,
    request: Request,
    tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    _check_form(request)

    if not settings.SMTP_HOST and settings.COOKIE_SECURE:
        raise HTTPException(status_code=409, detail="This site can't send email")

    try:
        letter = request_reset(db, details.email)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    _send_later(tasks, letter)


@router.post("/reset", status_code=204)
def reset(
    details: ResetRequest, request: Request, db: Session = Depends(get_db)
):
    check_origin(request)

    try:
        is_done = reset_password(db, details.token, details.password)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    if not is_done:
        raise HTTPException(status_code=410, detail=EXPIRED)
