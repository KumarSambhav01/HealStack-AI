import hashlib
import hmac
import re
import secrets
import threading
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple

from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.models.user import EmailToken, User, UserSession

SESSION_LIFETIME = timedelta(days=7)

MIN_PASSWORD_LENGTH = 10

SIGN_UP_LIFETIME = timedelta(hours=24)
RESET_LIFETIME = timedelta(hours=1)

# So that nobody's inbox can be flooded through the forms.
MAX_EMAILS_PER_HOUR = 3

EMAIL = re.compile(r"[a-z0-9._%+'-]{1,64}@(?:[a-z0-9-]{1,63}\.)+[a-z]{2,63}")

# scrypt is slow and needs memory on purpose, so that stolen hashes are
# expensive to guess.
SCRYPT = {"n": 2 ** 15, "r": 8, "p": 1, "maxmem": 64 * 1024 * 1024}

# Each calculation takes 32 MB, so many sign-ins at once could use up the
# memory of a small server. The others wait.
_SCRYPT_SLOTS = threading.Semaphore(4)


def hash_token(token: str) -> str:
    """For long random tokens. Passwords need hash_password instead."""
    return hashlib.sha256(token.encode()).hexdigest()


def _scrypt(password: str, salt: bytes) -> bytes:
    with _SCRYPT_SLOTS:
        return hashlib.scrypt(password.encode(), salt=salt, **SCRYPT)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    key = _scrypt(password, salt)
    return f"scrypt${salt.hex()}${key.hex()}"


def verify_password(password: str, stored: str) -> bool:
    _, salt, key = stored.split("$")
    given = _scrypt(password, bytes.fromhex(salt))
    return hmac.compare_digest(given, bytes.fromhex(key))


_UNKNOWN_USER_HASH = hash_password(secrets.token_hex(16))


def check_new_password(password: str):
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(
            f"The password needs at least {MIN_PASSWORD_LENGTH} characters."
        )


def save_user(db: Session, username: str, password: str) -> bool:
    """
    Create an owner, or give an existing user a new password and sign them out
    everywhere. Returns whether the user is new.
    """
    check_new_password(password)

    username = username.strip().lower()

    if not 1 <= len(username) <= 254:
        raise ValueError("The user name needs 1 to 254 characters.")

    user = db.query(User).filter(User.username == username).first()
    is_new = user is None

    if is_new:
        user = User(username=username, is_admin=True)
        db.add(user)
    else:
        db.query(UserSession).filter_by(user_id=user.id).delete()

    user.password_hash = hash_password(password)
    db.commit()

    return is_new


def sign_in(db: Session, username: str, password: str) -> Optional[str]:
    """Returns the session token, or None if the details are wrong."""
    user = (
        db.query(User)
        .filter(User.username == username.strip().lower())
        .first()
    )

    # Unknown names take just as long, so they can't be told apart.
    stored = user.password_hash if user else _UNKNOWN_USER_HASH

    if not verify_password(password, stored) or user is None:
        return None

    if user.is_blocked:
        return None

    return start_session(db, user)


def start_session(db: Session, user: User) -> str:
    token = secrets.token_urlsafe(32)
    db.add(UserSession(
        token_hash=hash_token(token),
        user_id=user.id,
        expires_at=datetime.now(timezone.utc) + SESSION_LIFETIME
    ))
    db.commit()
    return token


def get_session_user(db: Session, token: str) -> Optional[User]:
    session = (
        db.query(UserSession)
        .filter(
            UserSession.token_hash == hash_token(token),
            UserSession.expires_at > datetime.now(timezone.utc)
        )
        .first()
    )
    if session is None or session.user.is_blocked:
        return None
    return session.user


def sign_out(db: Session, token: str):
    db.query(UserSession).filter_by(token_hash=hash_token(token)).delete()
    db.commit()


# Public accounts


def sign_up_is_open() -> bool:
    # Without a mail server the links appear in the terminal. That is handy
    # for trying things out, but useless for visitors.
    return settings.SIGN_UP_OPEN and bool(
        settings.SMTP_HOST or not settings.COOKIE_SECURE
    )


def clean_email(email: str) -> str:
    email = email.strip().lower()
    if len(email) > 254 or not EMAIL.fullmatch(email):
        raise ValueError("This is not a valid email address.")
    return email


def _create_token(
    db: Session,
    email: str,
    purpose: str,
    lifetime: timedelta,
    password_hash: Optional[str] = None
) -> Optional[str]:
    """Returns None if this address already got enough emails."""
    now = datetime.now(timezone.utc)
    recent = db.query(EmailToken).filter(
        EmailToken.email == email,
        EmailToken.created_at > now - timedelta(hours=1)
    ).count()

    if recent >= MAX_EMAILS_PER_HOUR:
        return None

    token = secrets.token_urlsafe(32)
    db.add(EmailToken(
        token_hash=hash_token(token),
        email=email,
        purpose=purpose,
        password_hash=password_hash,
        expires_at=now + lifetime
    ))
    db.commit()
    return token


def _use_token(db: Session, token: str, purpose: str) -> Optional[EmailToken]:
    """The row is locked, so a link works only once."""
    return (
        db.query(EmailToken)
        .filter(
            EmailToken.token_hash == hash_token(token),
            EmailToken.purpose == purpose,
            EmailToken.expires_at > datetime.now(timezone.utc)
        )
        .with_for_update()
        .first()
    )


Letter = Tuple[str, str, str]


def request_sign_up(
    db: Session, email: str, password: str
) -> Optional[Letter]:
    """
    Returns the email to send: recipient, subject and text. The visitor must
    not learn whether the address already has an account; only the email says
    so.
    """
    email = clean_email(email)
    check_new_password(password)

    # Calculated in both cases, so that both take equally long.
    password_hash = hash_password(password)
    site = settings.ALLOWED_ORIGINS[0]

    if db.query(User).filter_by(username=email).first():
        token = _create_token(db, email, "RESET", RESET_LIFETIME)
        if token is None:
            return None
        return email, "You already have an account", (
            "Someone, probably you, tried to sign up with this address. It "
            f"already has an account, so just sign in:\n\n{site}/login\n\n"
            "Forgot the password? Choose a new one within an hour:\n\n"
            f"{site}/reset#{token}\n\n"
            "If this was not you, ignore this email."
        )

    token = _create_token(
        db, email, "SIGN_UP", SIGN_UP_LIFETIME, password_hash
    )
    if token is None:
        return None
    return email, "Confirm your email address", (
        "Open this link within 24 hours to finish signing up:\n\n"
        f"{site}/confirm#{token}\n\n"
        "If you did not sign up for HealStack, ignore this email. Without "
        "the link no account is created."
    )


def confirm_sign_up(db: Session, token: str) -> Optional[str]:
    """Creates the account. Returns its email address."""
    found = _use_token(db, token, "SIGN_UP")

    if found is None:
        return None

    email = found.email
    if db.query(User).filter_by(username=email).first() is None:
        db.add(User(username=email, password_hash=found.password_hash))

    db.query(EmailToken).filter_by(email=email, purpose="SIGN_UP").delete()
    db.commit()
    return email


def request_reset(db: Session, email: str) -> Optional[Letter]:
    email = clean_email(email)
    user = db.query(User).filter_by(username=email).first()

    if user is None or user.is_blocked:
        return None

    token = _create_token(db, email, "RESET", RESET_LIFETIME)
    if token is None:
        return None
    return email, "Choose a new password", (
        "Open this link within an hour to choose a new password:\n\n"
        f"{settings.ALLOWED_ORIGINS[0]}/reset#{token}\n\n"
        "If you did not ask for this, ignore this email. Your password stays "
        "the same."
    )


def reset_password(db: Session, token: str, password: str) -> bool:
    check_new_password(password)
    found = _use_token(db, token, "RESET")
    user = found and db.query(User).filter_by(username=found.email).first()

    if not user:
        return False

    change_password(db, user, password)
    return True


def change_password(db: Session, user: User, password: str):
    """Also signs out everywhere and makes earlier links worthless."""
    check_new_password(password)
    user.password_hash = hash_password(password)
    db.query(UserSession).filter_by(user_id=user.id).delete()
    db.query(EmailToken).filter_by(email=user.username).delete()
    db.commit()
