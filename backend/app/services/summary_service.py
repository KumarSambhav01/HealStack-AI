from sqlalchemy.orm import Session

from backend.app.ai_engine.summary_writer import write_summary
from backend.app.core.config import settings
from backend.app.models.computer import Computer
from backend.app.models.incident import Incident
from backend.app.models.incident_summary import IncidentSummary
from backend.app.services.timeline_service import get_timeline


def collect_facts(db: Session, incident: Incident) -> str:
    computer = db.get(Computer, incident.computer_id)
    cause = incident.root_cause

    lines = [
        f"Incident: {incident.title}",
        f"Computer: {computer.name}",
        f"Current status: {incident.status.lower()}",
        f"Details: {incident.description or 'none'}"
    ]

    if cause:
        lines.append(
            f"Likely cause ({cause.confidence.lower()} confidence): "
            f"{cause.cause}"
        )
        lines += [f"Evidence: {line}" for line in cause.evidence]
    else:
        lines.append("Likely cause: unknown")

    lines.append("Timeline, times in UTC:")
    lines += [
        f"{event['time']:%Y-%m-%d %H:%M:%S} {event['text']}"
        for event in get_timeline(db, incident)
    ]

    return "\n".join(lines)


def create_summary(db: Session, incident: Incident) -> IncidentSummary:
    """Raises SummaryError when the model can't be used."""
    facts = collect_facts(db, incident)
    incident_id = incident.id

    # The model can take a minute. Don't keep a transaction open meanwhile.
    db.commit()

    text = write_summary(facts)

    summary = db.merge(IncidentSummary(
        incident_id=incident_id,
        text=text,
        model=settings.AI_MODEL[:100]
    ))
    db.commit()
    db.refresh(summary)

    return summary
