from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.ai_engine.anomaly_detector import (
    METRICS,
    MIN_HISTORY,
    AnomalyDetector
)
from backend.app.models.anomaly import Anomaly
from backend.app.models.computer import LOCAL_COMPUTER_ID
from backend.app.models.monitoring_metric import MonitoringMetric
from backend.app.services.settings_service import get_setting, put_setting

LAST_CHECKED = "anomalies_checked_up_to"

# About a day and a half of readings.
HISTORY_SIZE = 2000

# The most readings to check in one go, such as on the very first run.
MAX_NEW = 60

# Any fixed number: it names the database lock used below.
LOCK_ID = 7301


def run_anomaly_detection(
    db: Session,
    computer_id: int = LOCAL_COMPUTER_ID
):
    """
    Check the readings that have not been checked yet, each one only once.
    Returns the new anomalies.
    """
    # Two runs at the same time (the scheduler and an API call) would check
    # the same readings, so the second one waits here for the first.
    db.execute(
        text("SELECT pg_advisory_xact_lock(:lock, :computer)"),
        {"lock": LOCK_ID, "computer": computer_id}
    )

    # What is normal differs from computer to computer.
    setting = LAST_CHECKED

    if computer_id != LOCAL_COMPUTER_ID:
        setting += f":{computer_id}"

    last_checked = int(get_setting(db, setting) or 0)

    readings = (
        db.query(MonitoringMetric)
        .filter(MonitoringMetric.computer_id == computer_id)
        .order_by(MonitoringMetric.id.desc())
        .limit(HISTORY_SIZE + MAX_NEW)
        .all()
    )[::-1]

    unchecked = sum(reading.id > last_checked for reading in readings)
    new_count = min(unchecked, MAX_NEW, len(readings) - MIN_HISTORY)

    if new_count <= 0:
        db.commit()
        return []

    history, new = readings[:-new_count], readings[-new_count:]

    results = AnomalyDetector.detect(
        [_as_dict(reading) for reading in history],
        [_as_dict(reading) for reading in new]
    )

    saved = [
        Anomaly(
            metric_id=reading.id,
            metric_type=result.metric_type,
            metric_value=result.metric_value,
            typical_value=result.typical_value,
            anomaly_score=result.score,
            status="detected",
            created_at=reading.created_at
        )
        for reading, result in zip(new, results)
        if result
    ]

    db.add_all(saved)
    put_setting(db, setting, str(new[-1].id))
    db.commit()

    for anomaly in saved:
        db.refresh(anomaly)

    print(
        f"[ANOMALY DETECTOR] Computer: {computer_id} Checked: {len(new)} "
        f"Anomalies: {len(saved)}"
    )

    return saved


def _as_dict(reading: MonitoringMetric):
    return {metric: float(getattr(reading, metric)) for metric in METRICS}
