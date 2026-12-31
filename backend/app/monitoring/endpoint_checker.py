from backend.app.monitoring.background_loop import BackgroundLoop
from backend.app.services.endpoint_service import BATCH, check_due_endpoints


class EndpointChecker(BackgroundLoop):
    """
    Checks people's backends when they are due.
    """

    @staticmethod
    def interval_seconds():
        return 5

    @staticmethod
    def _run_cycle():
        # A full batch means that more are probably waiting.
        while check_due_endpoints() == BATCH:
            pass
