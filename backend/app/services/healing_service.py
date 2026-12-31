from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from backend.app.healing.actions import ACTIONS, ActionRun
from backend.app.healing.policy import MAX_FAILED_ATTEMPTS
from backend.app.healing.verifier import last_metric_id, verify
from backend.app.models.healing_action import HealingAction
from backend.app.models.incident import Incident
from backend.app.services.alert_service import alert_healed
from backend.app.services.settings_service import is_automatic_healing_on

UNFINISHED_STATUSES = ("PENDING", "RUNNING")


class HealingError(Exception):
    """A healing request that was refused before anything ran."""

    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.message = message


def _now():
    return datetime.now(timezone.utc)


def count_failed_attempts(db: Session, incident_id: int) -> int:
    return (
        db.query(HealingAction)
        .filter(
            HealingAction.incident_id == incident_id,
            or_(
                HealingAction.status == "FAILED",
                HealingAction.verification_status == "NOT_RECOVERED"
            )
        )
        .count()
    )


def _reserve(
    db: Session,
    incident_id: int,
    action_type: str,
    triggered_by: str
) -> HealingAction:
    """
    Check every rule and record the attempt before anything runs.
    The incident row is locked, so two requests can't pass at the same time.
    """
    incident = (
        db.query(Incident)
        .filter(Incident.id == incident_id)
        .with_for_update()
        .first()
    )

    if incident is None:
        raise HealingError(404, "Incident not found")

    if incident.healing_action != action_type:
        raise HealingError(
            422,
            f"{action_type} is not allowed for "
            f"{incident.incident_type} incidents"
        )

    if incident.status == "HEALING":
        raise HealingError(409, "This incident is already being healed")

    if incident.status != "OPEN":
        raise HealingError(409, f"This incident is {incident.status.lower()}")

    failed_attempts = count_failed_attempts(db, incident_id)

    if failed_attempts >= MAX_FAILED_ATTEMPTS:
        raise HealingError(
            409,
            f"Healing did not help after {failed_attempts} attempts. "
            "This incident needs a person."
        )

    action = HealingAction(
        incident_id=incident_id,
        action_type=action_type,
        triggered_by=triggered_by,
        is_simulated=ACTIONS[action_type].is_simulated
    )
    db.add(action)
    incident.status = "HEALING"

    try:
        db.commit()
    except IntegrityError:
        raise HealingError(
            409, "The same action is already running for another incident"
        )

    return action


def execute_healing_action(
    db: Session,
    incident_id: int,
    action_type: str,
    triggered_by: str = "MANUAL"
) -> HealingAction:
    """
    Run one approved action for an incident and record what happened.

    Raises HealingError when the request is refused. An action that fails
    does not raise: its record is returned with the FAILED status.
    """
    try:
        record = _reserve(db, incident_id, action_type, triggered_by)
    except HealingError:
        db.rollback()
        raise

    incident_type = record.incident.incident_type
    target = record.incident.target
    metric_id_before = last_metric_id(db)

    record.status = "RUNNING"
    record.started_at = _now()
    db.commit()

    run = ActionRun(target=target)
    error = None
    verification = "SKIPPED"

    try:
        ACTIONS[action_type].execute(run)
        status = "SUCCEEDED"
    except Exception as e:
        status = "FAILED"
        error = str(e) or type(e).__name__

    # A simulated action can't have fixed anything, so nothing is checked
    # and the incident stays open.
    if status == "SUCCEEDED" and not record.is_simulated:
        try:
            recovered, evidence = verify(
                db, incident_type, metric_id_before, target
            )
            verification = "RECOVERED" if recovered else "NOT_RECOVERED"
            run.log(evidence)
        except Exception as e:
            db.rollback()
            verification = "NOT_RECOVERED"
            error = f"The recovery check failed: {e}"

    record.status = status
    record.verification_status = verification
    record.logs = "\n".join(run.logs)
    record.error_message = error
    record.completed_at = _now()

    if verification == "RECOVERED":
        record.incident.status = "RESOLVED"
        record.incident.resolved_at = record.completed_at
    else:
        record.incident.status = "OPEN"

    db.commit()

    print(
        f"[HEALING] Incident={incident_id} Action={action_type} "
        f"Trigger={triggered_by} "
        f"Status={status} Verification={verification}"
    )

    if not record.is_simulated:
        alert_healed(
            db,
            record.incident,
            is_fixed=verification == "RECOVERED",
            details=error or " ".join(run.logs),
            gives_up=(
                count_failed_attempts(db, incident_id) >= MAX_FAILED_ATTEMPTS
            )
        )

    return record


def get_healing_history(
    db: Session,
    incident_id: Optional[int] = None,
    status: Optional[str] = None,
    limit: int = 50,
    offset: int = 0
):
    query = db.query(HealingAction).options(joinedload(HealingAction.incident))

    if incident_id is not None:
        query = query.filter(HealingAction.incident_id == incident_id)

    if status is not None:
        query = query.filter(HealingAction.status == status)

    return (
        query
        .order_by(HealingAction.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


def get_healing_summary(db: Session) -> dict:
    real = db.query(HealingAction).filter(HealingAction.is_simulated.is_(False))
    fixed = real.filter(HealingAction.verification_status == "RECOVERED")
    finished = real.filter(HealingAction.status.not_in(UNFINISHED_STATUSES))

    average = (
        fixed.join(HealingAction.incident)
        .with_entities(func.avg(
            HealingAction.completed_at - Incident.created_at
        ))
        .scalar()
    )

    return {
        "automatic": is_automatic_healing_on(db),
        "fixed": fixed.count(),
        "not_fixed": finished.count() - fixed.count(),
        "average_recovery_seconds": average and average.total_seconds()
    }


def recover_interrupted_actions(db: Session) -> int:
    """
    Called once at startup. An attempt that is still unfinished then was cut
    off when the backend stopped, so record that and reopen its incident.
    """
    interrupted = (
        db.query(HealingAction)
        .filter(HealingAction.status.in_(UNFINISHED_STATUSES))
        .all()
    )

    for record in interrupted:
        record.status = "FAILED"
        record.verification_status = "SKIPPED"
        record.error_message = "Interrupted: the backend stopped while it ran"
        record.completed_at = _now()

    db.flush()

    db.query(Incident).filter(Incident.status == "HEALING").update(
        {"status": "OPEN"}, synchronize_session=False
    )

    db.commit()

    return len(interrupted)
