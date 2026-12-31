from datetime import datetime
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.models.endpoint import Endpoint
from backend.app.models.user import User, UserSession

router = APIRouter(
    prefix="/api/v1/users",
    tags=["Users"]
)


class UserResponse(BaseModel):
    id: int
    username: str
    is_admin: bool
    is_blocked: bool
    created_at: datetime
    # Only how many. What people check is their own business.
    backends: int


class UserChange(BaseModel):
    is_blocked: bool


@router.get("/", response_model=List[UserResponse])
def list_users(db: Session = Depends(get_db)):
    rows = (
        db.query(User, func.count(Endpoint.id))
        .outerjoin(Endpoint)
        .group_by(User.id)
        .order_by(User.id.desc())
        .limit(500)
    )
    return [
        {
            "id": user.id,
            "username": user.username,
            "is_admin": user.is_admin,
            "is_blocked": user.is_blocked,
            "created_at": user.created_at,
            "backends": backends
        }
        for user, backends in rows
    ]


@router.put("/{user_id}", status_code=204)
def change_user(
    user_id: int, change: UserChange, db: Session = Depends(get_db)
):
    user = db.get(User, user_id)

    if user is None:
        raise HTTPException(status_code=404, detail="User not found")

    if user.is_admin:
        raise HTTPException(status_code=409, detail="An owner can't be blocked")

    # Blocked users are signed out, and their backends are no longer checked.
    user.is_blocked = change.is_blocked
    db.query(UserSession).filter_by(user_id=user.id).delete()
    db.commit()
