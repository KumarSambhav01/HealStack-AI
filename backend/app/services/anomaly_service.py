from typing import Optional

from sqlalchemy.orm import Session

from backend.app.models.anomaly import Anomaly


def _newest_first(db: Session):
    """
    Anomalies saved before step 4 have no metric_id. They were duplicates
    with a made-up score, so they are kept in the database but not shown.
    """
    return (
        db.query(Anomaly)
        .filter(Anomaly.metric_id.is_not(None))
        .order_by(Anomaly.created_at.desc())
    )


def get_all_anomalies(
    db: Session,
    limit: Optional[int] = None
):
    return _newest_first(db).limit(limit).all()


def get_latest_anomaly(db: Session):
    return _newest_first(db).first()
