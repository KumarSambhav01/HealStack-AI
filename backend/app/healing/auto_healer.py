from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from backend.app.core.database import SessionLocal
from backend.app.healing import containers
from backend.app.healing.actions import ACTIONS
from backend.app.healing.policy import (
    ACTION_FOR_INCIDENT,
    MAX_FAILED_ATTEMPTS,
    RESTART_CONTAINER
)
from backend.app.models.computer import LOCAL_COMPUTER_ID
from backend.app.models.healing_action import HealingAction
from backend.app.models.incident import Incident
from backend.app.monitoring.background_loop import BackgroundLoop
from backend.app.services.healing_service import (
    HealingError,
    count_failed_attempts,
    execute_healing_action
)
from backend.app.services.settings_service import is_automatic_healing_on

# Simulated actions fix nothing, so running them by themselves is pointless.
AUTOMATIC_TYPES = [
    incident_type
    for incident_type, action in ACTION_FOR_INCIDENT.items()
    if not ACTIONS[action].is_simulated
]


def _is_due(db: Session, incident_id: int) -> bool:
    """Wait one minute after the first failed attempt, two after the second."""
    failed = count_failed_attempts(db, incident_id)

    if failed >= MAX_FAILED_ATTEMPTS:
        return False

    if failed == 0:
        return True

    last = (
        db.query(HealingAction)
        .filter(HealingAction.incident_id == incident_id)
        .order_by(HealingAction.id.desc())
        .first()
    )
    finished = last.completed_at or last.created_at

    return datetime.now(timezone.utc) - finished > timedelta(minutes=failed)


def heal_open_incidents(db: Session) -> int:
    """Heal what can be healed, if the switch is on. Returns the attempts."""
    if not is_automatic_healing_on(db):
        return 0

    open_incidents = (
        db.query(Incident.id, Incident.incident_type)
        .filter(
            Incident.status == "OPEN",
            Incident.computer_id == LOCAL_COMPUTER_ID,
            Incident.incident_type.in_(AUTOMATIC_TYPES)
        )
        .order_by(Incident.id)
        .all()
    )
    attempts = 0

    for incident_id, incident_type in open_incidents:
        # The switch may be turned off while earlier incidents are healed.
        if not is_automatic_healing_on(db):
            break

        if not _is_due(db, incident_id):
            continue

        action = ACTION_FOR_INCIDENT[incident_type]

        # Without Docker every attempt would fail, and after three of them
        # HealStack would give up on a container it never really tried.
        if (
            action == RESTART_CONTAINER
            and not containers.is_docker_available()
        ):
            continue

        try:
            execute_healing_action(
                db,
                incident_id,
                action,
                triggered_by="AUTOMATIC"
            )
            attempts += 1
        except HealingError:
            pass  # someone else was faster, or it is no longer open

    return attempts


class AutoHealer(BackgroundLoop):
    """
    Heals open incidents without anyone pressing a button.
    """

    @staticmethod
    def interval_seconds():
        return 5

    @staticmethod
    def _run_cycle():
        with SessionLocal() as db:
            heal_open_incidents(db)
