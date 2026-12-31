from typing import Optional

from sqlalchemy.orm import Session

from backend.app.ai_engine import root_cause
from backend.app.models.incident import Incident
from backend.app.models.root_cause import RootCause


def save_root_cause(
    db: Session,
    incident: Incident,
    programs: Optional[dict] = None
):
    """
    Look for the cause right after an incident opens, while the traces are
    fresh. A problem in here must never stop the incident itself.
    """
    if incident.incident_type not in root_cause.RULES:
        return

    try:
        finding = root_cause.analyze(db, incident, programs)

        db.merge(RootCause(
            incident_id=incident.id,
            cause=finding.cause,
            confidence=finding.confidence,
            evidence=finding.evidence
        ))
        db.commit()

        print(
            f"[ROOT CAUSE] Incident={incident.id} "
            f"Confidence={finding.confidence} Cause={finding.cause}"
        )

    except Exception as e:
        db.rollback()
        print(f"[ROOT CAUSE ERROR] {e}")
