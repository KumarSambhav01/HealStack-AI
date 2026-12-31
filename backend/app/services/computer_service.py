import secrets
from datetime import datetime, timedelta, timezone
from typing import List

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.models.computer import LOCAL_COMPUTER_ID, Computer
from backend.app.services.auth_service import hash_token
from backend.app.services.incident_service import (
    report_incident,
    resolve_open_incidents
)
from backend.app.services.monitoring_metric_service import get_latest_metric

# Agents send a reading every minute.
OFFLINE_AFTER = timedelta(minutes=3)


class ComputerError(Exception):
    pass


def _is_online(computer: Computer) -> bool:
    return (
        computer.last_seen_at is not None
        and datetime.now(timezone.utc) - computer.last_seen_at <= OFFLINE_AFTER
    )


def list_computers(db: Session) -> List[dict]:
    return [
        {
            "id": computer.id,
            "name": computer.name,
            "is_local": computer.id == LOCAL_COMPUTER_ID,
            "is_online": (
                computer.id == LOCAL_COMPUTER_ID or _is_online(computer)
            ),
            "last_seen_at": computer.last_seen_at,
            "latest_metric": get_latest_metric(db, computer.id)
        }
        for computer in db.query(Computer).order_by(Computer.id)
    ]


def _check_name(name: str) -> str:
    name = name.strip()

    if not name:
        raise ComputerError("Give the computer a name")

    return name


def add_computer(db: Session, name: str):
    """Returns the computer and its token, which can't be shown again."""
    token = secrets.token_urlsafe(32)
    computer = Computer(name=_check_name(name), token_hash=hash_token(token))
    db.add(computer)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ComputerError("A computer with this name already exists")

    return computer, token


def remove_computer(db: Session, computer_id: int) -> bool:
    """Also removes its readings and incidents, through the database."""
    if computer_id == LOCAL_COMPUTER_ID:
        raise ComputerError("The computer HealStack runs on can't be removed")

    removed = db.query(Computer).filter(Computer.id == computer_id).delete()
    db.commit()

    return removed > 0


def mark_seen(db: Session, computer: Computer):
    computer.last_seen_at = datetime.now(timezone.utc)
    db.commit()
    resolve_open_incidents(db, ["COMPUTER_OFFLINE"], computer_id=computer.id)


def check_computers(db: Session, watching_since: datetime):
    """
    Open an incident for each computer whose agent has gone quiet.
    watching_since: time before it, when HealStack was off, does not count.
    """
    now = datetime.now(timezone.utc)

    if now - watching_since <= OFFLINE_AFTER:
        return

    remote = (
        db.query(Computer)
        .filter(
            Computer.id != LOCAL_COMPUTER_ID,
            Computer.last_seen_at.is_not(None)
        )
        .all()
    )

    for computer in remote:
        if not _is_online(computer):
            report_incident(db, {
                "incident_type": "COMPUTER_OFFLINE",
                "computer_id": computer.id,
                "title": f"{computer.name} is not answering",
                "description": (
                    "Its agent has sent nothing for more than "
                    f"{int(OFFLINE_AFTER.total_seconds() // 60)} minutes."
                ),
                "severity": "HIGH"
            })

