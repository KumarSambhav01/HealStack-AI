from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from backend.app.core.clock import utc_now
from backend.app.core.config import settings
from backend.app.core.database import SessionLocal
from backend.app.models.endpoint import EndpointCheck
from backend.app.models.monitoring_metric import MonitoringMetric
from backend.app.models.user import EmailToken, UserSession
from backend.app.monitoring.background_loop import BackgroundLoop


def delete_old_data(db: Session):
    """
    Readings pile up at more than 500,000 a year per computer. Incidents and
    the healing history are few and are kept.
    """
    limit = utc_now() - timedelta(days=settings.KEEP_READINGS_DAYS)

    readings = (
        db.query(MonitoringMetric)
        .filter(MonitoringMetric.created_at < limit)
        .delete(synchronize_session=False)
    )
    db.query(UserSession).filter(
        UserSession.expires_at < datetime.now(timezone.utc)
    ).delete(synchronize_session=False)
    db.query(EmailToken).filter(
        EmailToken.expires_at < datetime.now(timezone.utc)
    ).delete(synchronize_session=False)
    db.query(EndpointCheck).filter(
        EndpointCheck.checked_at
        < datetime.now(timezone.utc) - timedelta(days=settings.KEEP_CHECKS_DAYS)
    ).delete(synchronize_session=False)

    db.commit()

    if readings:
        print(f"[CLEANER] Deleted {readings} old readings")


class Cleaner(BackgroundLoop):
    """
    Deletes data that is no longer needed, once at startup and then daily.
    """

    @staticmethod
    def interval_seconds():
        return 24 * 60 * 60

    @staticmethod
    def _run_cycle():
        with SessionLocal() as db:
            delete_old_data(db)
