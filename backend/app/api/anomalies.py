from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.app.core.database import get_db

from backend.app.models.computer import LOCAL_COMPUTER_ID
from backend.app.schemas.anomaly import AnomalyResponse

from backend.app.services.anomaly_service import (
    get_all_anomalies,
    get_latest_anomaly
)

from backend.app.services.anomaly_detection_service import (
    run_anomaly_detection
)

router = APIRouter(
    prefix="/api/v1/anomalies",
    tags=["Anomalies"]
)


@router.get("/", response_model=List[AnomalyResponse])
def get_anomalies(
    limit: Optional[int] = Query(None, ge=1, le=1000),
    computer_id: int = LOCAL_COMPUTER_ID,
    db: Session = Depends(get_db)
):
    return get_all_anomalies(db, limit, computer_id)


@router.get("/latest", response_model=Optional[AnomalyResponse])
def get_latest(
    computer_id: int = LOCAL_COMPUTER_ID,
    db: Session = Depends(get_db)
):
    return get_latest_anomaly(db, computer_id)


@router.post("/run", response_model=List[AnomalyResponse])
def run_detection(
    db: Session = Depends(get_db)
):
    return run_anomaly_detection(db)