from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from backend.app.models.computer import LOCAL_COMPUTER_ID
from backend.app.models.healing_action import HealingAction
from backend.app.models.incident import Incident
from backend.app.models.monitoring_metric import MonitoringMetric
from backend.app.core.config import settings
from backend.app.monitoring.health_checker import HealthChecker
from backend.app.schemas.incident import (
    IncidentCreate,
    IncidentUpdate
)

from backend.app.services.alert_service import alert_opened
from backend.app.services.monitoring_metric_service import get_all_metrics
from backend.app.services.root_cause_service import save_root_cause

ACTIVE_STATUSES = ("OPEN", "HEALING")

METRIC_BY_TYPE = {
    "CPU": "cpu_usage",
    "MEMORY": "memory_usage",
    "DISK": "disk_usage"
}


class IncidentConflict(Exception):
    """The incident is in a state that does not allow this change."""


def create_incident(
    db: Session,
    incident: IncidentCreate
):
    db_incident = Incident(
        title=incident.title,
        description=incident.description,
        severity=incident.severity
    )

    db.add(db_incident)
    db.commit()
    db.refresh(db_incident)

    return db_incident


def report_incident(
    db: Session,
    data: dict,
    programs: Optional[dict] = None
):
    """
    Record a detected problem. While an incident of the same type (on the
    same computer and for the same target) is still active it is updated, so
    one problem never becomes many incidents.

    Returns the incident and whether it is new.
    """
    incident = (
        db.query(Incident)
        .filter(
            Incident.computer_id == data.get(
                "computer_id", LOCAL_COMPUTER_ID
            ),
            Incident.incident_type == data["incident_type"],
            Incident.target.is_not_distinct_from(data.get("target")),
            Incident.status.in_(ACTIVE_STATUSES)
        )
        .order_by(Incident.id.desc())
        .first()
    )

    is_new = incident is None

    if is_new:
        incident = Incident(**data)
        db.add(incident)
    else:
        incident.description = data["description"]
        incident.severity = data["severity"]

    db.commit()
    db.refresh(incident)

    if is_new:
        save_root_cause(db, incident, programs)
        alert_opened(db, incident)

    return incident, is_new


def resolve_recovered_incidents(
    db: Session,
    computer_id: int = LOCAL_COMPUTER_ID
):
    """
    Resolve open incidents once their metric has been normal for several
    readings in a row. A single low reading is not enough, because usage
    often dips for a moment in the middle of a problem.
    """
    readings = get_all_metrics(db, settings.RECOVERY_READINGS, computer_id)

    if len(readings) < settings.RECOVERY_READINGS:
        return 0

    thresholds = HealthChecker.thresholds()

    recovered_types = [
        incident_type
        for incident_type, metric in METRIC_BY_TYPE.items()
        if all(
            getattr(reading, metric) <= thresholds[metric]
            for reading in readings
        )
    ]

    return resolve_open_incidents(
        db, recovered_types, computer_id=computer_id
    )


def resolve_open_incidents(
    db: Session,
    incident_types: list,
    target: Optional[str] = None,
    computer_id: int = LOCAL_COMPUTER_ID
):
    """
    Resolve the open incidents of these types. One that is being healed is
    left alone: the healing engine decides about it.
    """
    resolved = (
        db.query(Incident)
        .filter(
            Incident.computer_id == computer_id,
            Incident.incident_type.in_(incident_types),
            Incident.target.is_not_distinct_from(target),
            Incident.status == "OPEN"
        )
        .update(
            {
                "status": "RESOLVED",
                "resolved_at": datetime.now(timezone.utc)
            },
            synchronize_session=False
        )
    )

    db.commit()

    return resolved


def close_incidents_for_missing_targets(
    db: Session,
    incident_type: str,
    existing_targets: List[str]
):
    """Close open incidents about something that no longer exists."""
    incidents = (
        db.query(Incident)
        .filter(
            Incident.incident_type == incident_type,
            Incident.status == "OPEN",
            Incident.target.not_in(existing_targets)
        )
        .all()
    )

    for incident in incidents:
        incident.status = "CLOSED"
        incident.resolved_at = datetime.now(timezone.utc)
        incident.description = (
            "The container was removed or is no longer managed."
        )

    db.commit()


def get_incidents(
    db: Session
):
    incidents = (
        db.query(Incident)
        .options(
            joinedload(Incident.computer),
            selectinload(Incident.root_cause),
            selectinload(Incident.summary)
        )
        .order_by(Incident.id.desc())
        .all()
    )

    gaps = monitoring_gaps(db)

    for incident in incidents:
        incident.includes_downtime = (
            incident.incident_type in METRIC_BY_TYPE
            and incident.resolved_at is not None
            and any(
                start < incident.resolved_at and end > incident.created_at
                for start, end in gaps.get(incident.computer_id, [])
            )
        )

    return incidents


def monitoring_gaps(
    db: Session
) -> Dict[int, list]:
    """
    For each computer the periods without readings, when it or HealStack was
    off. An incident can't be resolved during one, so it may look longer than
    it really was.
    """
    previous = func.lag(MonitoringMetric.created_at).over(
        partition_by=MonitoringMetric.computer_id,
        order_by=MonitoringMetric.created_at
    )
    readings = select(
        MonitoringMetric.computer_id,
        previous.label("start"),
        MonitoringMetric.created_at.label("end")
    ).subquery()

    rows = db.execute(
        select(readings)
        .where(readings.c.end - readings.c.start > timedelta(
            seconds=max(180, 3 * settings.MONITORING_INTERVAL_SECONDS)
        ))
    )
    gaps = defaultdict(list)

    for computer_id, start, end in rows:
        # Metric times are stored in UTC without a time zone.
        gaps[computer_id].append((
            start.replace(tzinfo=timezone.utc),
            end.replace(tzinfo=timezone.utc)
        ))

    return gaps


def get_incident_by_id(
    db: Session,
    incident_id: int
):
    return (
        db.query(Incident)
        .filter(Incident.id == incident_id)
        .first()
    )


def update_incident(
    db: Session,
    incident_id: int,
    incident_data: IncidentUpdate
):
    incident = (
        db.query(Incident)
        .filter(Incident.id == incident_id)
        .with_for_update()
        .first()
    )

    if not incident:
        return None

    if incident.status == "HEALING":
        raise IncidentConflict("This incident is being healed right now")

    update_data = incident_data.model_dump(
        exclude_unset=True
    )

    for key, value in update_data.items():
        setattr(incident, key, value)

    if "status" in update_data:
        if incident.status in ACTIVE_STATUSES:
            incident.resolved_at = None
        elif incident.resolved_at is None:
            incident.resolved_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(incident)

    return incident


def delete_incident(
    db: Session,
    incident_id: int
):
    incident = (
        db.query(Incident)
        .filter(Incident.id == incident_id)
        .first()
    )

    if not incident:
        return False

    if db.query(HealingAction).filter_by(incident_id=incident_id).first():
        raise IncidentConflict(
            "This incident has a healing history, so it can't be deleted. "
            "Close it instead."
        )

    db.delete(incident)
    db.commit()

    return True
