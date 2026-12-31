import secrets
import threading
from datetime import datetime, timedelta, timezone
from typing import Optional

import requests
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.models.user import User
from backend.app.services.alert_service import (
    TELEGRAM_API,
    TIMEOUT_SECONDS,
    DeliveryError,
    deliver
)
from backend.app.services.auth_service import hash_token

CODE_LIFETIME = timedelta(minutes=30)

# Only one request at a time reads the messages, otherwise one of them could
# miss a message that the other has already taken.
_lock = threading.Lock()
_next_message = 0
_bot_name: Optional[str] = None


def _call(method: str, **values):
    try:
        response = requests.post(
            f"{TELEGRAM_API}/bot{settings.TELEGRAM_BOT_TOKEN}/{method}",
            json=values,
            timeout=TIMEOUT_SECONDS
        )
        answer = response.json()
        if response.status_code == 200:
            return answer["result"]
        print(f"[TELEGRAM ERROR] {method}: {answer.get('description')}")
    except (requests.RequestException, ValueError, KeyError) as e:
        # The text of the error can contain the bot's token.
        print(f"[TELEGRAM ERROR] {method}: {type(e).__name__}")
    raise DeliveryError("Telegram can't be reached right now. Try again later.")


def start_connecting(db: Session, user: User) -> str:
    """
    Returns a link that opens the bot with a secret code. Whoever sends this
    code to the bot owns the chat, so nobody can enter someone else's.
    """
    global _bot_name

    if _bot_name is None:
        _bot_name = _call("getMe")["username"]

    code = secrets.token_urlsafe(24)
    user.telegram_code_hash = hash_token(code)
    user.telegram_code_expires_at = datetime.now(timezone.utc) + CODE_LIFETIME
    db.commit()
    return f"https://t.me/{_bot_name}?start={code}"


def read_messages(db: Session):
    """Connect everyone whose code has arrived."""
    global _next_message

    with _lock:
        for _ in range(20):
            updates = _call(
                "getUpdates",
                offset=_next_message,
                allowed_updates=["message"]
            )
            for update in updates:
                _next_message = update["update_id"] + 1
                _connect(db, update.get("message") or {})
            if len(updates) < 100:
                break


def _connect(db: Session, message: dict):
    chat = message.get("chat") or {}
    command, _, code = (message.get("text") or "").partition(" ")

    if command != "/start" or not code or chat.get("type") != "private":
        return

    user = (
        db.query(User)
        .filter(
            User.telegram_code_hash == hash_token(code.strip()),
            User.telegram_code_expires_at > datetime.now(timezone.utc)
        )
        .first()
    )
    if user is None:
        return

    user.telegram_chat_id = str(chat["id"])
    user.telegram_code_hash = None
    user.telegram_code_expires_at = None
    db.commit()

    try:
        deliver(
            "TELEGRAM", "Connected",
            "Alerts about your backends will arrive here.",
            user.telegram_chat_id
        )
    except DeliveryError as e:
        print(f"[TELEGRAM ERROR] {e}")
