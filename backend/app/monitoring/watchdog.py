from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.database import SessionLocal
from backend.app.core.clock import utc_now
from backend.app.monitoring.background_loop import BackgroundLoop
from backend.app.services.computer_service import check_computers
from backend.app.services.incident_service import (
    report_incident,
    resolve_open_incidents
)
from backend.app.services.monitoring_metric_service import get_latest_metric


def stall_limit_seconds() -> int:
    return max(180, 3 * settings.MONITORING_INTERVAL_SECONDS)


def check_monitoring(db: Session, watching_since: datetime):
    """
    Open an incident when no reading has been saved for too long, and
    resolve it once readings arrive again.
    """
    latest = get_latest_metric(db)
    limit = timedelta(seconds=stall_limit_seconds())
    now = utc_now()

    if latest and now - latest.created_at <= limit:
        resolve_open_incidents(db, ["MONITOR_STALLED"])
        return

    # Time when the backend itself was off does not count.
    if now - watching_since <= limit:
        return

    report_incident(db, {
        "incident_type": "MONITOR_STALLED",
        "title": "Monitoring has stopped",
        "description": (
            "No new reading has been saved for more than "
            f"{stall_limit_seconds() // 60} minutes."
        ),
        "severity": "HIGH"
    })


class MonitoringWatchdog(BackgroundLoop):
    """
    Watches the monitoring loop from outside, because a loop that has
    stopped can't report itself.
    """

    _watching_since = None
    _last_cycle = None

    @classmethod
    def start(cls):
        cls._watching_since = utc_now()
        cls._last_cycle = None
        super().start()

    @staticmethod
    def interval_seconds():
        return 30

    @staticmethod
    def _run_cycle():
        now = utc_now()
        last = MonitoringWatchdog._last_cycle
        MonitoringWatchdog._last_cycle = now

        # If the watchdog itself was away for long, the computer was asleep.
        # Monitoring gets the usual time to catch up before that counts.
        if last and now - last > timedelta(minutes=2):
            MonitoringWatchdog._watching_since = now

        with SessionLocal() as db:
            since = MonitoringWatchdog._watching_since
            check_monitoring(db, since)
            check_computers(db, since.replace(tzinfo=timezone.utc))
