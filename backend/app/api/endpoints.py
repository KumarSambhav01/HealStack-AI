from datetime import datetime
from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from backend.app.ai_engine.outage_cause import explain
from backend.app.core.database import get_db
from backend.app.core.security import endpoint_limiter, require_user
from backend.app.models.endpoint import Endpoint, EndpointCheck, Outage
from backend.app.models.user import User
from backend.app.monitoring.http_probe import parse_address
from backend.app.services.endpoint_service import (
    add_endpoint,
    endpoint_limit,
    get_endpoint,
    history,
    update_endpoint,
    uptime
)

router = APIRouter(
    prefix="/api/v1/endpoints",
    tags=["Backends"]
)

HOURS = {"day": 24, "week": 7 * 24, "month": 30 * 24}


class NewEndpoint(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    url: str = Field(min_length=1, max_length=500)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = " ".join(value.split())
        if not value:
            raise ValueError("The name is empty")
        return value


class EndpointChange(NewEndpoint):
    is_paused: bool


class OutageResponse(BaseModel):
    id: int
    started_at: datetime
    ended_at: Optional[datetime]
    cause: str
    advice: str
    evidence: Optional[str]


class LastCheck(BaseModel):
    checked_at: datetime
    status_code: Optional[int]
    response_ms: Optional[int]
    # Why it failed, if it did
    cause: Optional[str]


class Uptime(BaseModel):
    percent: float
    response_ms: Optional[int]


class EndpointResponse(BaseModel):
    id: int
    name: str
    url: str
    is_paused: bool
    state: str
    created_at: datetime
    last_check: Optional[LastCheck]
    outage: Optional[OutageResponse]
    # Empty before the first check
    day: Optional[Uptime]


class EndpointList(BaseModel):
    limit: int
    endpoints: List[EndpointResponse]


class Point(BaseModel):
    time: datetime
    response_ms: Optional[int]
    failures: int


class EndpointDetails(EndpointResponse):
    week: Optional[Uptime]
    month: Optional[Uptime]
    history: List[Point]
    outages: List[OutageResponse]


def describe_outage(outage: Outage) -> dict:
    cause, advice = explain(outage.problem, outage.status_code)
    return {
        "id": outage.id,
        "started_at": outage.started_at,
        "ended_at": outage.ended_at,
        "cause": cause,
        "advice": advice,
        "evidence": outage.evidence
    }


def describe(db: Session, endpoint: Endpoint, day: Optional[dict]) -> dict:
    last = (
        db.query(EndpointCheck)
        .filter_by(endpoint_id=endpoint.id)
        .order_by(EndpointCheck.checked_at.desc())
        .first()
    )
    outage = (
        db.query(Outage)
        .filter_by(endpoint_id=endpoint.id, ended_at=None)
        .first()
    )
    return {
        "id": endpoint.id,
        "name": endpoint.name,
        "url": endpoint.url,
        "is_paused": endpoint.is_paused,
        "state": endpoint.state,
        "created_at": endpoint.created_at,
        "last_check": last and {
            "checked_at": last.checked_at,
            "status_code": last.status_code,
            "response_ms": last.response_ms,
            "cause": (
                explain(last.problem, last.status_code)[0]
                if last.problem else None
            )
        },
        "outage": outage and describe_outage(outage),
        "day": day
    }


def _clean_url(url: str) -> str:
    try:
        return parse_address(url).geturl()
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


def _find(db: Session, user: User, endpoint_id: int) -> Endpoint:
    endpoint = get_endpoint(db, user, endpoint_id)
    if endpoint is None:
        raise HTTPException(status_code=404, detail="Backend not found")
    return endpoint


@router.get("/", response_model=EndpointList)
def list_endpoints(
    user: User = Depends(require_user), db: Session = Depends(get_db)
):
    endpoints = (
        db.query(Endpoint)
        .filter_by(user_id=user.id)
        .order_by(Endpoint.id)
        .all()
    )
    day = uptime(db, [endpoint.id for endpoint in endpoints], 24)
    return {
        "limit": endpoint_limit(user),
        "endpoints": [
            describe(db, endpoint, day.get(endpoint.id))
            for endpoint in endpoints
        ]
    }


@router.post("/", response_model=EndpointResponse, status_code=201)
def create_endpoint(
    details: NewEndpoint,
    user: User = Depends(require_user),
    db: Session = Depends(get_db)
):
    url = _clean_url(details.url)
    endpoint_limiter.check_and_count(str(user.id))
    endpoint = add_endpoint(db, user, details.name, url)

    if endpoint is None:
        raise HTTPException(
            status_code=409,
            detail=f"You already have {endpoint_limit(user)} backends, "
                   "which is the limit"
        )
    return describe(db, endpoint, None)


@router.get("/{endpoint_id}", response_model=EndpointDetails)
def show_endpoint(
    endpoint_id: int,
    period: Literal["day", "week", "month"] = "day",
    user: User = Depends(require_user),
    db: Session = Depends(get_db)
):
    endpoint = _find(db, user, endpoint_id)
    ids = [endpoint.id]
    outages = (
        db.query(Outage)
        .filter_by(endpoint_id=endpoint.id)
        .order_by(Outage.started_at.desc())
        .limit(20)
    )
    return {
        **describe(db, endpoint, uptime(db, ids, 24).get(endpoint.id)),
        "week": uptime(db, ids, HOURS["week"]).get(endpoint.id),
        "month": uptime(db, ids, HOURS["month"]).get(endpoint.id),
        "history": history(db, endpoint.id, HOURS[period]),
        "outages": [describe_outage(outage) for outage in outages]
    }


@router.put("/{endpoint_id}", response_model=EndpointResponse)
def change_endpoint(
    endpoint_id: int,
    change: EndpointChange,
    user: User = Depends(require_user),
    db: Session = Depends(get_db)
):
    endpoint = _find(db, user, endpoint_id)
    url = _clean_url(change.url)
    endpoint_limiter.check_and_count(str(user.id))
    update_endpoint(db, endpoint, change.name, url, change.is_paused)
    return describe(
        db, endpoint, uptime(db, [endpoint.id], 24).get(endpoint.id)
    )


@router.delete("/{endpoint_id}", status_code=204)
def delete_endpoint(
    endpoint_id: int,
    user: User = Depends(require_user),
    db: Session = Depends(get_db)
):
    db.delete(_find(db, user, endpoint_id))
    db.commit()
