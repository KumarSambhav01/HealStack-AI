from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

from sqlalchemy import case, func
from sqlalchemy.orm import Session

from backend.app.ai_engine.outage_cause import explain
from backend.app.core.config import settings
from backend.app.core.database import SessionLocal
from backend.app.models.endpoint import Endpoint, EndpointCheck, Outage
from backend.app.models.user import User
from backend.app.monitoring import http_probe
from backend.app.monitoring.http_probe import ProbeResult
from backend.app.services.alert_service import (
    alert_outage_ended,
    alert_outage_started
)

INTERVAL = timedelta(seconds=60)

# One failed check can be bad luck, so a second one soon after decides.
RETRY = timedelta(seconds=20)
FAILURES_FOR_OUTAGE = 2

# Problems that this server's own connection could cause.
NETWORK_PROBLEMS = {"DNS", "UNREACHABLE", "TIMEOUT"}

MAX_ENDPOINTS_OWNER = 100

BATCH = 100
WORKERS = 30


def now() -> datetime:
    return datetime.now(timezone.utc)


# For the owner of the endpoints


def get_endpoint(db: Session, user: User, endpoint_id: int):
    """Other people's endpoints look exactly like missing ones."""
    return (
        db.query(Endpoint)
        .filter_by(id=endpoint_id, user_id=user.id)
        .first()
    )


def endpoint_limit(user: User) -> int:
    if user.is_admin:
        return MAX_ENDPOINTS_OWNER
    return settings.MAX_BACKENDS_PER_USER


def add_endpoint(
    db: Session, user: User, name: str, url: str
) -> Optional[Endpoint]:
    """Returns None if the user already has as many as allowed."""
    # Locked, so that two requests at once can't both take the last place.
    db.query(User).filter_by(id=user.id).with_for_update().one()

    if db.query(Endpoint).filter_by(user_id=user.id).count() >= endpoint_limit(
        user
    ):
        db.rollback()
        return None

    endpoint = Endpoint(user_id=user.id, name=name, url=url)
    db.add(endpoint)
    db.commit()
    return endpoint


def update_endpoint(
    db: Session, endpoint: Endpoint, name: str, url: str, is_paused: bool
):
    if url != endpoint.url or is_paused:
        # An open outage was about the old address, or nobody will notice
        # its end any more.
        db.query(Outage).filter_by(
            endpoint_id=endpoint.id, ended_at=None
        ).update({"ended_at": now()})
        endpoint.state = "WAITING"
        endpoint.failures = 0

    if url != endpoint.url or endpoint.is_paused:
        endpoint.next_check_at = now()

    endpoint.name = name
    endpoint.url = url
    endpoint.is_paused = is_paused
    db.commit()


def uptime(db: Session, endpoint_ids: List[int], hours: int) -> Dict[int, dict]:
    """Share of good checks, and the average time of the good ones."""
    rows = (
        db.query(
            EndpointCheck.endpoint_id,
            func.count(),
            func.count(EndpointCheck.problem),
            func.avg(EndpointCheck.response_ms).filter(
                EndpointCheck.problem.is_(None)
            )
        )
        .filter(
            EndpointCheck.endpoint_id.in_(endpoint_ids),
            EndpointCheck.checked_at > now() - timedelta(hours=hours)
        )
        .group_by(EndpointCheck.endpoint_id)
    )
    return {
        endpoint_id: {
            "percent": 100 * (total - failed) / total,
            "response_ms": None if average is None else round(average)
        }
        for endpoint_id, total, failed, average in rows
    }


def history(db: Session, endpoint_id: int, hours: int) -> List[dict]:
    """At most 144 points, however long the period is."""
    end = now()
    width = timedelta(hours=hours) / 144
    slot = func.date_bin(width, EndpointCheck.checked_at, end)
    rows = (
        db.query(
            slot,
            func.avg(EndpointCheck.response_ms).filter(
                EndpointCheck.problem.is_(None)
            ),
            func.sum(case((EndpointCheck.problem.is_(None), 0), else_=1))
        )
        .filter(
            EndpointCheck.endpoint_id == endpoint_id,
            EndpointCheck.checked_at > end - timedelta(hours=hours)
        )
        .group_by(slot)
        .order_by(slot)
    )
    return [
        {
            "time": start + width / 2,
            "response_ms": None if average is None else round(average),
            "failures": failures
        }
        for start, average, failures in rows
    ]


# Checking


def check_due_endpoints() -> int:
    """
    Check everything that is due. No database connection is held while the
    answers are awaited. Returns how many were checked.
    """
    with SessionLocal() as db:
        due = (
            db.query(Endpoint.id, Endpoint.url)
            .join(User)
            .filter(
                Endpoint.next_check_at <= now(),
                Endpoint.is_paused.is_(False),
                User.is_blocked.is_(False)
            )
            .order_by(Endpoint.next_check_at)
            .limit(BATCH)
            .all()
        )

    if not due:
        return 0

    with ThreadPoolExecutor(WORKERS) as pool:
        results = list(pool.map(_probe_safely, [url for _, url in due]))

    # If nothing at all could be reached, it may be us who are offline. Then
    # nobody must be told that their backend is down.
    problems = {result.problem for result in results if result}
    if problems and problems <= NETWORK_PROBLEMS:
        if not http_probe.internet_works():
            print("[CHECKER] This server is offline, so results are ignored")
            with SessionLocal() as db:
                db.query(Endpoint).filter(
                    Endpoint.id.in_([endpoint_id for endpoint_id, _ in due])
                ).update({"next_check_at": now() + RETRY})
                db.commit()
            return 0

    with SessionLocal() as db:
        for (endpoint_id, url), result in zip(due, results):
            if result is not None:
                record_check(db, endpoint_id, url, result)
            else:
                db.query(Endpoint).filter_by(id=endpoint_id).update(
                    {"next_check_at": now() + INTERVAL}
                )
                db.commit()

    return len(due)


def _probe_safely(url: str) -> Optional[ProbeResult]:
    try:
        return http_probe.probe(url)
    except Exception as e:
        # A mistake in our own code must not look like someone's outage.
        print(f"[CHECKER ERROR] {type(e).__name__}: {e}")
        return None


def record_check(
    db: Session, endpoint_id: int, url: str, result: ProbeResult
):
    endpoint = (
        db.query(Endpoint).filter_by(id=endpoint_id).with_for_update().first()
    )

    if endpoint is None or endpoint.url != url or endpoint.is_paused:
        # Changed while the check was running
        db.rollback()
        return

    time = now()
    is_ok = result.problem is None
    started = ended = None

    db.add(EndpointCheck(
        endpoint_id=endpoint_id,
        checked_at=time,
        problem=result.problem,
        status_code=result.status_code,
        response_ms=result.response_ms
    ))

    if is_ok:
        if endpoint.state == "DOWN":
            ended = (
                db.query(Outage)
                .filter_by(endpoint_id=endpoint_id, ended_at=None)
                .first()
            )
            if ended:
                ended.ended_at = time
        endpoint.state = "UP"
        endpoint.failures = 0
    else:
        endpoint.failures += 1
        if (
            endpoint.failures >= FAILURES_FOR_OUTAGE
            and endpoint.state != "DOWN"
        ):
            endpoint.state = "DOWN"
            started = Outage(
                endpoint_id=endpoint_id,
                started_at=time,
                problem=result.problem,
                status_code=result.status_code,
                evidence=_slower_before(db, endpoint_id)
            )
            db.add(started)

    undecided = not is_ok and endpoint.state != "DOWN"
    endpoint.next_check_at = time + (RETRY if undecided else INTERVAL)
    db.commit()

    if started:
        cause, advice = explain(started.problem, started.status_code)
        alert_outage_started(db, endpoint, started, cause, advice)
    if ended:
        alert_outage_ended(db, endpoint, ended)


def _slower_before(db: Session, endpoint_id: int) -> Optional[str]:
    """Whether the last answers before the outage were unusually slow."""
    times = [
        ms for ms, in (
            db.query(EndpointCheck.response_ms)
            .filter(
                EndpointCheck.endpoint_id == endpoint_id,
                EndpointCheck.problem.is_(None)
            )
            .order_by(EndpointCheck.checked_at.desc())
            .limit(65)
        )
    ]
    last, usual = times[:5], sorted(times[5:])

    if len(usual) < 20:
        return None

    typical = usual[len(usual) // 2]
    recent = sorted(last)[2]

    if recent < 3 * typical or recent < typical + 200:
        return None

    return (
        f"Its answers had become slower just before: {recent} ms, where "
        f"{typical} ms is typical. That often means it was overloaded."
    )
