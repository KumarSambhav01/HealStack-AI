from backend.app.core.config import settings
from backend.app.core.database import SessionLocal
from backend.app.monitoring.background_loop import BackgroundLoop
from backend.app.monitoring.monitoring_service import MonitoringService


class MonitoringScheduler(BackgroundLoop):
    """
    Runs one monitoring cycle at a fixed interval in the background.
    """

    @staticmethod
    def interval_seconds():
        return settings.MONITORING_INTERVAL_SECONDS

    @staticmethod
    def _run_cycle():
        with SessionLocal() as db:
            result = MonitoringService.run_monitoring_cycle(db)

        print(
            f"[MONITORING] "
            f"Incidents Created: {result['incidents_created']} "
            f"Updated: {result['incidents_updated']} "
            f"Resolved: {result['incidents_resolved']}"
        )
