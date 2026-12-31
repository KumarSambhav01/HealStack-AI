import psutil

from backend.app.core.clock import utc_now


class MetricsCollector:
    """
    Collects system metrics from the host machine.
    """

    @staticmethod
    def collect_metrics():
        return {
            "cpu_usage": psutil.cpu_percent(interval=1),
            "memory_usage": psutil.virtual_memory().percent,
            "disk_usage": psutil.disk_usage("/").percent,
            "timestamp": utc_now().isoformat()
        }