import hmac
import ipaddress
import threading
import time
from typing import Dict, List

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.database import get_db
from backend.app.models.computer import Computer
from backend.app.models.user import User
from backend.app.services.auth_service import get_session_user, hash_token

SESSION_COOKIE = "healstack_session"

SECRET_HEADER = "x-healstack-secret"
VISITOR_HEADER = "x-healstack-visitor"


def comes_from_website(request: Request) -> bool:
    """
    When the website runs elsewhere, this server is open to the internet.
    Whoever goes around the website could pretend to have any address.
    """
    if not settings.PROXY_SECRET or request.url.path == "/health":
        return True

    return hmac.compare_digest(
        request.headers.get(SECRET_HEADER, "").encode(),
        settings.PROXY_SECRET.encode()
    )


def check_origin(request: Request):
    """
    Refuse changes that another website tries to make through the browser of
    a signed-in user.
    """
    origin = request.headers.get("origin")

    if (
        request.method not in ("GET", "HEAD")
        and origin is not None
        and origin not in settings.ALLOWED_ORIGINS
    ):
        raise HTTPException(
            status_code=403,
            detail=(
                f"Requests from {origin[:100]} are not allowed. If this is "
                "your own address, add it to ALLOWED_ORIGINS in .env."
            )
        )


def require_user(
    request: Request,
    db: Session = Depends(get_db)
) -> User:
    check_origin(request)

    token = request.cookies.get(SESSION_COOKIE)
    user = get_session_user(db, token) if token else None

    if user is None:
        raise HTTPException(status_code=401, detail="Please sign in")

    return user


def require_admin(user: User = Depends(require_user)) -> User:
    """For everything about the computer HealStack itself runs on."""
    if not user.is_admin:
        raise HTTPException(
            status_code=403, detail="Only the owner of this site can do this"
        )
    return user


def require_agent(
    request: Request,
    db: Session = Depends(get_db)
) -> Computer:
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    computer = None

    if scheme.lower() == "bearer" and token:
        computer = (
            db.query(Computer)
            .filter(Computer.token_hash == hash_token(token))
            .first()
        )

    if computer is None:
        raise HTTPException(status_code=401, detail="Unknown agent token")

    return computer


def client_address(request: Request) -> str:
    """
    Behind a web server, uvicorn takes the address from X-Forwarded-For. One
    IPv6 connection has a whole /64 network of addresses, so it counts as one.
    """
    if settings.PROXY_SECRET:
        # Set by our website, see frontend/src/proxy.ts
        address = request.headers.get(VISITOR_HEADER, "unknown")
    else:
        address = request.client.host if request.client else "unknown"
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return address[:50]
    if ip.version == 6:
        return str(ipaddress.ip_network((ip, 64), strict=False))
    return address


class RateLimiter:
    """
    Allows each key a number of events in a period. Kept in memory, so a
    restart clears it.
    """

    # When this many keys are remembered, old ones are thrown out.
    MAX_KEYS = 10_000

    def __init__(self, limit: int, minutes: int, message: str):
        self.limit = limit
        self.seconds = minutes * 60
        self.message = message
        self._events: Dict[str, List[float]] = {}
        self._lock = threading.Lock()

    def _recent(self, key: str) -> List[float]:
        start = time.monotonic() - self.seconds
        return [t for t in self._events.get(key, []) if t > start]

    def check(self, key: str):
        with self._lock:
            if len(self._recent(key)) >= self.limit:
                raise HTTPException(status_code=429, detail=self.message)

    def count(self, key: str):
        with self._lock:
            if len(self._events) >= self.MAX_KEYS:
                self._events = {
                    k: recent for k in self._events
                    if (recent := self._recent(k))
                }
            self._events[key] = [*self._recent(key), time.monotonic()]

    def check_and_count(self, key: str):
        self.check(key)
        self.count(key)

    def clear(self):
        with self._lock:
            self._events.clear()


# Wrong passwords per address
sign_in_limiter = RateLimiter(
    10, 15, "Too many wrong attempts. Wait 15 minutes, then try again."
)

# Forms that send an email, per address
email_limiter = RateLimiter(
    10, 60, "Too many requests. Wait an hour, then try again."
)

# New or changed addresses per user, because each one is opened right away
endpoint_limiter = RateLimiter(
    20, 60, "Too many changes. Wait an hour, then try again."
)

# Everything that makes HealStack talk to Telegram or the mail server
message_limiter = RateLimiter(
    20, 60, "Too many requests. Wait an hour, then try again."
)

LIMITERS = [sign_in_limiter, email_limiter, endpoint_limiter, message_limiter]
