from datetime import datetime, timedelta, timezone
from typing import List

from sqlalchemy.orm import Session

from backend.app.models.anomaly import Anomaly
from backend.app.models.incident import Incident
from backend.app.models.monitoring_metric import MonitoringMetric

BEFORE = timedelta(minutes=10)

MAX_ANOMALIES = 10


def get_timeline(db: Session, incident: Incident) -> List[dict]:
    """Everything known about an incident, oldest first."""
    events = [_event(incident.created_at, "OPENED", "Incident opened")]

    for action in incident.healing_actions:
        who = (
            "automatically"
            if action.triggered_by == "AUTOMATIC" else "by hand"
        )
        events.append(_event(
            action.started_at or action.created_at,
            "HEALING_STARTED",
            f"Healing started {who}"
        ))

        if action.completed_at:
            fixed = action.verification_status == "RECOVERED"
            events.append(_event(
                action.completed_at,
                "HEALING_FIXED" if fixed else "HEALING_FAILED",
                action.error_message or action.logs.replace("\n", " ")
            ))

    if incident.resolved_at:
        events.append(_event(
            incident.resolved_at,
            "RESOLVED",
            "Closed by hand"
            if incident.status == "CLOSED" else "Incident resolved"
        ))

    events += _anomalies(db, incident)

    # Python's sort keeps the order above for events at the same moment.
    return sorted(events, key=lambda event: event["time"])


def _event(time, kind, text):
    return {"time": time, "kind": kind, "text": text}


def _anomalies(db: Session, incident: Incident) -> List[dict]:
    end = incident.resolved_at or datetime.now(timezone.utc)

    # Anomaly times are stored in UTC without a time zone.
    def naive(value):
        return value.astimezone(timezone.utc).replace(tzinfo=None)

    rows = (
        db.query(Anomaly)
        .join(MonitoringMetric, MonitoringMetric.id == Anomaly.metric_id)
        .filter(
            MonitoringMetric.computer_id == incident.computer_id,
            Anomaly.created_at.between(
                naive(incident.created_at - BEFORE), naive(end)
            )
        )
        .order_by(Anomaly.created_at)
        .limit(MAX_ANOMALIES)
    )

    names = {
        "cpu_usage": "CPU", "memory_usage": "memory", "disk_usage": "disk"
    }

    return [
        _event(
            row.created_at.replace(tzinfo=timezone.utc),
            "ANOMALY",
            f"Unusual {names[row.metric_type]} reading: "
            f"{row.metric_value:.0f}%, where {row.typical_value:.0f}% "
            "is typical"
        )
        for row in rows
    ]
