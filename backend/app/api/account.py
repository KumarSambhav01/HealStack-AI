from typing import Dict

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.api.auth import set_session_cookie
from backend.app.core.config import settings
from backend.app.core.database import get_db
from backend.app.core.security import (
    SESSION_COOKIE,
    message_limiter,
    require_user,
    sign_in_limiter
)
from backend.app.models.user import User
from backend.app.services.alert_service import (
    DeliveryError,
    send_test,
    user_channels
)
from backend.app.services.auth_service import (
    change_password,
    start_session,
    verify_password
)
from backend.app.services.telegram_service import (
    read_messages,
    start_connecting
)

router = APIRouter(
    prefix="/api/v1/account",
    tags=["Account"]
)


class AccountResponse(BaseModel):
    username: str
    is_admin: bool
    email_alerts: bool
    # Whether this site can send them at all
    email_available: bool
    telegram_available: bool
    # Where alerts go right now, by channel
    channels: Dict[str, str]


class AccountChange(BaseModel):
    email_alerts: bool


class PasswordChange(BaseModel):
    current: str = Field(min_length=1, max_length=200)
    new: str = Field(max_length=200)


class PasswordProof(BaseModel):
    password: str = Field(min_length=1, max_length=200)


def _require_password(user: User, password: str):
    # Someone at an unlocked computer must not be able to guess here either.
    key = f"user {user.id}"
    sign_in_limiter.check(key)

    if not verify_password(password, user.password_hash):
        sign_in_limiter.count(key)
        raise HTTPException(status_code=403, detail="The password is wrong")


def _describe(user: User) -> dict:
    return {
        "username": user.username,
        "is_admin": user.is_admin,
        "email_alerts": user.email_alerts,
        "email_available": bool(settings.SMTP_HOST),
        "telegram_available": bool(settings.TELEGRAM_BOT_TOKEN),
        "channels": user_channels(user)
    }


@router.get("/", response_model=AccountResponse)
def get_account(user: User = Depends(require_user)):
    return _describe(user)


@router.put("/", response_model=AccountResponse)
def change_account(
    change: AccountChange,
    user: User = Depends(require_user),
    db: Session = Depends(get_db)
):
    user.email_alerts = change.email_alerts
    db.commit()
    return _describe(user)


@router.put("/password", status_code=204)
def new_password(
    change: PasswordChange,
    response: Response,
    user: User = Depends(require_user),
    db: Session = Depends(get_db)
):
    _require_password(user, change.current)

    try:
        change_password(db, user, change.new)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    # Every other browser is signed out now. This one stays.
    set_session_cookie(response, start_session(db, user))


@router.post("/delete", status_code=204)
def delete_account(
    proof: PasswordProof,
    response: Response,
    user: User = Depends(require_user),
    db: Session = Depends(get_db)
):
    _require_password(user, proof.password)

    if user.is_admin:
        raise HTTPException(
            status_code=409,
            detail="The owner's account can't be deleted here"
        )

    # The database deletes everything that belongs to the user with it.
    db.query(User).filter_by(id=user.id).delete()
    db.commit()
    response.delete_cookie(SESSION_COOKIE)


@router.post("/test", response_model=Dict[str, str])
def test_alerts(user: User = Depends(require_user)):
    channels = user_channels(user)

    if not channels:
        raise HTTPException(
            status_code=409, detail="No alert channel is active yet"
        )

    message_limiter.check_and_count(str(user.id))
    results = send_test(channels)

    if not user.is_admin:
        # Details of the mail server are not for visitors.
        results = {
            channel: "It could not be sent. Try again later." if problem else ""
            for channel, problem in results.items()
        }
    return results


class TelegramLink(BaseModel):
    url: str


def _telegram(work, *details):
    if not settings.TELEGRAM_BOT_TOKEN:
        raise HTTPException(
            status_code=409, detail="Telegram is not set up on this site"
        )
    try:
        return work(*details)
    except DeliveryError as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.post("/telegram", response_model=TelegramLink)
def connect_telegram(
    user: User = Depends(require_user), db: Session = Depends(get_db)
):
    message_limiter.check_and_count(str(user.id))
    return {"url": _telegram(start_connecting, db, user)}


@router.post("/telegram/finish", response_model=AccountResponse)
def finish_telegram(
    user: User = Depends(require_user), db: Session = Depends(get_db)
):
    message_limiter.check_and_count(str(user.id))
    _telegram(read_messages, db)
    db.refresh(user)

    if user.telegram_chat_id is None:
        raise HTTPException(
            status_code=409,
            detail="Nothing has arrived yet. Press Start in Telegram first."
        )
    return _describe(user)


@router.delete("/telegram", status_code=204)
def disconnect_telegram(
    user: User = Depends(require_user), db: Session = Depends(get_db)
):
    user.telegram_chat_id = None
    db.commit()
