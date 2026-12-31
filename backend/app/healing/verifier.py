"""
Checks whether a problem is really gone, using evidence collected after the
healing action finished. "It ran" is not the same as "it worked".
"""
import time
from typing import Tuple

from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.healing import temp_files
from backend.app.models.monitoring_metric import MonitoringMetric
from backend.app.monitoring.health_checker import HealthChecker
from backend.app.monitoring.metrics_collector import MetricsCollector

DISK_READINGS = 3
NEW_METRIC_TIMEOUT_SECONDS = 15


def last_metric_id(db: Session) -> int:
    return db.query(func.max(MonitoringMetric.id)).scalar() or 0


def verify(
    db: Session,
    incident_type: str,
    metric_id_before: int
) -> Tuple[bool, str]:
    """Returns whether the problem is gone, and the evidence for it."""
    if incident_type == "TEMP_FILES":
        size = temp_files.folder_size_mb()
        limit = settings.TEMP_FOLDER_LIMIT_MB
        return size <= limit, (
            f"The folder now holds {size:.0f} MB (limit {limit} MB)."
        )

    if incident_type == "DISK":
        readings = [
            MetricsCollector.collect_metrics()["disk_usage"]
            for _ in range(DISK_READINGS)
        ]
        limit = HealthChecker.DISK_THRESHOLD
        return max(readings) <= limit, (
            f"Disk usage is now {readings[-1]}% (limit {limit:g}%)."
        )

    if incident_type == "MONITOR_STALLED":
        deadline = time.monotonic() + NEW_METRIC_TIMEOUT_SECONDS

        while time.monotonic() < deadline:
            db.rollback()  # end the transaction, to see new rows
            if last_metric_id(db) > metric_id_before:
                return True, "A new reading was saved after the restart."
            time.sleep(0.5)

        return False, "No new reading arrived after the restart."

    raise ValueError(f"No recovery check exists for {incident_type}")
