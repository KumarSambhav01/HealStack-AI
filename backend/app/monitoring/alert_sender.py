from backend.app.core.database import SessionLocal
from backend.app.monitoring.background_loop import BackgroundLoop
from backend.app.services.alert_service import send_pending_alerts


class AlertSender(BackgroundLoop):
    """
    Delivers stored alerts, and tries again when a delivery fails.
    """

    @staticmethod
    def interval_seconds():
        return 5

    @staticmethod
    def _run_cycle():
        with SessionLocal() as db:
            send_pending_alerts(db)
