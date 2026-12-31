from datetime import datetime, timezone

from sqlalchemy.orm import Session

from backend.app.models.incident import Incident
from backend.app.core.config import settings
from backend.app.monitoring.health_checker import HealthChecker
from backend.app.schemas.incident import (
    IncidentCreate,
    IncidentUpdate
)

from backend.app.services.monitoring_metric_service import get_all_metrics

ACTIVE_STATUSES = ("OPEN", "HEALING")

METRIC_BY_TYPE = {
    "CPU": "cpu_usage",
    "MEMORY": "memory_usage",
    "DISK": "disk_usage"
}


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
    data: dict
):
    """
    Record a detected problem. While an incident of the same type is still
    active it is updated, so one problem never becomes many incidents.

    Returns the incident and whether it is new.
    """
    incident = (
        db.query(Incident)
        .filter(
            Incident.incident_type == data["incident_type"],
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

    return incident, is_new


def resolve_recovered_incidents(
    db: Session
):
    """
    Resolve open incidents once their metric has been normal for several
    readings in a row. A single low reading is not enough, because usage
    often dips for a moment in the middle of a problem.
    """
    readings = get_all_metrics(db, settings.RECOVERY_READINGS)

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

    resolved = (
        db.query(Incident)
        .filter(
            Incident.incident_type.in_(recovered_types),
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


def get_incidents(
    db: Session
):
    return (
        db.query(Incident)
        .order_by(Incident.id.desc())
        .all()
    )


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
        .first()
    )

    if not incident:
        return None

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

    db.delete(incident)
    db.commit()

    return True
