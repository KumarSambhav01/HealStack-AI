from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.app.core.database import get_db

from backend.app.models.computer import LOCAL_COMPUTER_ID

from backend.app.monitoring.metrics_collector import MetricsCollector
from backend.app.monitoring.health_checker import HealthChecker

from backend.app.services.monitoring_metric_service import (
    get_all_metrics,
    get_latest_metric,
    get_metrics_summary
)

router = APIRouter(
    prefix="/api/v1/monitoring",
    tags=["Monitoring"]
)


@router.get("/metrics")
def get_metrics():
    return MetricsCollector.collect_metrics()


@router.get("/health")
def get_health():
    metrics = MetricsCollector.collect_metrics()

    issues = HealthChecker.evaluate(metrics)

    return {
        "healthy": len(issues) == 0,
        "issues": issues
    }


@router.get("/history")
def get_monitoring_history(
    limit: Optional[int] = Query(None, ge=1, le=1440),
    computer_id: int = LOCAL_COMPUTER_ID,
    db: Session = Depends(get_db)
):
    return get_all_metrics(db, limit, computer_id)


@router.get("/latest")
def get_latest_monitoring_metric(
    computer_id: int = LOCAL_COMPUTER_ID,
    db: Session = Depends(get_db)
):
    return get_latest_metric(db, computer_id)


@router.get("/dashboard")
def get_dashboard_data(
    computer_id: int = LOCAL_COMPUTER_ID,
    db: Session = Depends(get_db)
):
    latest_metric = get_latest_metric(db, computer_id)

    summary = get_metrics_summary(db, computer_id)

    return {
        "latest_metric": latest_metric,
        "summary": summary,
        "thresholds": HealthChecker.thresholds()
    }
