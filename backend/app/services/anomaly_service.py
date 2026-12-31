from typing import Optional

from sqlalchemy.orm import Session

from backend.app.models.anomaly import Anomaly
from backend.app.models.computer import LOCAL_COMPUTER_ID
from backend.app.models.monitoring_metric import MonitoringMetric


def _newest_first(db: Session, computer_id: int):
    """
    Anomalies saved before step 4 have no metric_id. They were duplicates
    with a made-up score, so they are kept in the database but not shown.
    """
    return (
        db.query(Anomaly)
        .join(MonitoringMetric, MonitoringMetric.id == Anomaly.metric_id)
        .filter(MonitoringMetric.computer_id == computer_id)
        .order_by(Anomaly.created_at.desc())
    )


def get_all_anomalies(
    db: Session,
    limit: Optional[int] = None,
    computer_id: int = LOCAL_COMPUTER_ID
):
    return _newest_first(db, computer_id).limit(limit).all()


def get_latest_anomaly(
    db: Session,
    computer_id: int = LOCAL_COMPUTER_ID
):
    return _newest_first(db, computer_id).first()
