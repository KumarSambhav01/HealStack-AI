from datetime import datetime
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from backend.app.ai_engine import summary_writer
from backend.app.core.config import settings
from backend.app.core.database import get_db
from backend.app.models.alert import Alert
from backend.app.services.alert_service import configured_channels, send_test

router = APIRouter(
    prefix="/api/v1/system",
    tags=["System"]
)


class AlertResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    incident_id: int
    channel: str
    subject: str
    status: str
    error: Optional[str]
    created_at: datetime


class SystemResponse(BaseModel):
    alert_channels: List[str]
    recent_alerts: List[AlertResponse]
    # Empty when no model is set up
    ai_model: Optional[str]


@router.get("/", response_model=SystemResponse)
def get_system(db: Session = Depends(get_db)):
    return {
        "alert_channels": configured_channels(),
        "recent_alerts": (
            # Not the alerts about other people's backends
            db.query(Alert)
            .filter(Alert.incident_id.isnot(None))
            .order_by(Alert.id.desc())
            .limit(10)
            .all()
        ),
        "ai_model": (
            settings.AI_MODEL if summary_writer.is_configured() else None
        )
    }


@router.post("/alerts/test", response_model=Dict[str, str])
def test_alerts():
    channels = configured_channels()
    if not channels:
        raise HTTPException(
            status_code=409,
            detail="No alert channel is set up in .env yet"
        )
    return send_test(dict.fromkeys(channels))
