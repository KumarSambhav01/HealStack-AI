import secrets
from typing import Optional

from fastapi import Header, HTTPException

from backend.app.core.config import settings


def require_healing_key(x_api_key: Optional[str] = Header(None)):
    """Only callers that know HEALING_API_KEY may change anything."""
    if not settings.HEALING_API_KEY:
        raise HTTPException(
            status_code=503,
            detail=(
                "Healing is not set up yet. Run "
                "python scripts/create_healing_key.py in the project folder, "
                "then restart the backend and the frontend."
            )
        )

    if not secrets.compare_digest(
        (x_api_key or "").encode(),
        settings.HEALING_API_KEY.encode()
    ):
        raise HTTPException(
            status_code=401,
            detail="The healing key is missing or wrong"
        )
