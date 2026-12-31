from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from backend.app.ai_engine.outage_cause import PROBLEMS, explain
from backend.app.core.config import settings
from backend.app.main import app
from backend.app.models.alert import Alert
from backend.app.models.endpoint import Endpoint, EndpointCheck, Outage
from backend.app.models.user import User
from backend.app.monitoring import http_probe
from backend.app.monitoring.cleaner import delete_old_data
from backend.app.monitoring.http_probe import ProbeResult

from backend.app.services.alert_service import MAX_ALERTS_PER_DAY
from backend.app.services.endpoint_service import check_due_endpoints, now
from conftest import sign_in_client

URL = "/api/v1/endpoints/"
GOOD = ProbeResult(None, 200, 120)
BAD = ProbeResult("STATUS", 502, 80)
DARK = ProbeResult("TIMEOUT")


@pytest.fixture
def answers(monkeypatch):
    """What each address answers. Good unless changed."""
    results = {}
    monkeypatch.setattr(
        http_probe, "probe", lambda url: results.get(url, GOOD)
    )
    monkeypatch.setattr(settings, "SMTP_HOST", "mail.example")
    return results


def add(client, name="My API", url="https://api.example.com/health"):
    response = client.post(URL, json={"name": name, "url": url})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def check(db, times=1):
    for _ in range(times):
        db.query(Endpoint).update({"next_check_at": now()})
        db.commit()
        check_due_endpoints()
    db.expire_all()


def show(client, endpoint_id, period="day"):
    response = client.get(f"{URL}{endpoint_id}?period={period}")
    assert response.status_code == 200, response.text
    return response.json()


def test_from_adding_to_recovery(visitor, db, answers):
    endpoint_id = add(visitor)
    url = "https://api.example.com/health"
    assert show(visitor, endpoint_id)["state"] == "WAITING"

    # Due right away, then not again for a minute
    assert check_due_endpoints() == 1
    assert check_due_endpoints() == 0
    assert show(visitor, endpoint_id)["state"] == "UP"

    answers[url] = BAD
    check(db)
    details = show(visitor, endpoint_id)
    assert details["state"] == "UP" and details["outage"] is None
    wait = db.query(Endpoint).one().next_check_at - now()
    assert wait < timedelta(seconds=21)

    check(db, 3)
    details = show(visitor, endpoint_id)
    assert details["state"] == "DOWN"
    assert "status 502" in details["outage"]["cause"]
    assert details["day"]["percent"] == 20
    assert details["day"]["response_ms"] == 120

    answers[url] = GOOD
    check(db, 2)
    details = show(visitor, endpoint_id)
    assert details["state"] == "UP" and details["outage"] is None
    assert details["outages"][0]["ended_at"]
    assert sum(p["failures"] for p in details["history"]) == 4

    alerts = db.query(Alert).order_by(Alert.id).all()
    assert [(a.subject, a.recipient) for a in alerts] == [
        ("My API is down", "ann@example.com"),
        ("My API works again", "ann@example.com")
    ]
    assert f"/backends/{endpoint_id}" in alerts[0].body
    # The owner of the site does not see them.
    owner = sign_in_client(TestClient(app), db)
    assert owner.get("/api/v1/system/").json()["recent_alerts"] == []


def test_people_only_see_their_own(visitor, db):
    endpoint_id = add(visitor)
    for name, is_admin in (("eve@example.com", False), ("tester", True)):
        other = sign_in_client(TestClient(app), db, name, is_admin)
        assert other.get(URL).json()["endpoints"] == []
        one = f"{URL}{endpoint_id}"
        change = {"name": "x", "url": "https://x.example", "is_paused": True}
        assert other.get(one).status_code == 404
        assert other.put(one, json=change).status_code == 404
        assert other.delete(one).status_code == 404
    assert show(visitor, endpoint_id)["name"] == "My API"


def test_limit_per_user(visitor, monkeypatch):
    monkeypatch.setattr(settings, "MAX_BACKENDS_PER_USER", 2)
    first = add(visitor)
    add(visitor)
    body = {"name": "x", "url": "https://x.example"}
    assert visitor.post(URL, json=body).status_code == 409
    assert visitor.delete(f"{URL}{first}").status_code == 204
    add(visitor)


def test_adding_again_and_again_is_limited(visitor):
    codes = set()
    for _ in range(25):
        response = visitor.post(
            URL, json={"name": "x", "url": "https://x.example"}
        )
        codes.add(response.status_code)
        if response.status_code == 201:
            visitor.delete(f"{URL}{response.json()['id']}")
    assert codes == {201, 429}


@pytest.mark.parametrize("name, url", [
    ("x", "http://localhost:8000"), ("x", "http://user:pw@x.example"),
    ("x", "ftp://x.example"), ("  ", "https://x.example")
])
def test_bad_input(visitor, name, url):
    response = visitor.post(URL, json={"name": name, "url": url})
    assert response.status_code == 422


def test_pause_change_and_delete(visitor, db, answers):
    endpoint_id = add(visitor)
    answers["https://api.example.com/health"] = BAD
    check(db, 2)

    def change(**values):
        response = visitor.put(f"{URL}{endpoint_id}", json={
            "name": "My API", "url": "https://api.example.com/health",
            "is_paused": False, **values
        })
        assert response.status_code == 200
        return response.json()

    # A new name changes nothing else
    assert change(name="New name")["state"] == "DOWN"

    paused = change(is_paused=True)
    assert (paused["state"], paused["outage"]) == ("WAITING", None)
    count = db.query(EndpointCheck).count()
    check(db)
    assert db.query(EndpointCheck).count() == count

    change(url="https://new.example/")
    assert check_due_endpoints() == 1
    assert show(visitor, endpoint_id)["state"] == "UP"

    assert visitor.delete(f"{URL}{endpoint_id}").status_code == 204
    assert db.query(Outage).count() == db.query(Alert).count() == 0


def test_answer_for_an_old_address_is_ignored(visitor, db, monkeypatch):
    endpoint_id = add(visitor)

    def change_meanwhile(url):
        visitor.put(f"{URL}{endpoint_id}", json={
            "name": "x", "url": "https://new.example", "is_paused": False
        })
        return BAD

    monkeypatch.setattr(http_probe, "probe", change_meanwhile)
    check_due_endpoints()
    assert db.query(EndpointCheck).count() == 0


def test_nobody_is_blamed_when_we_are_offline(
    visitor, db, answers, monkeypatch
):
    endpoint_id = add(visitor)
    answers["https://api.example.com/health"] = DARK
    monkeypatch.setattr(http_probe, "internet_works", lambda: False)
    check(db, 3)
    assert db.query(EndpointCheck).count() == 0
    assert show(visitor, endpoint_id)["state"] == "WAITING"

    monkeypatch.setattr(http_probe, "internet_works", lambda: True)
    check(db, 2)
    assert show(visitor, endpoint_id)["state"] == "DOWN"


def test_our_own_mistake_is_not_an_outage(visitor, db, monkeypatch):
    add(visitor)

    def broken(url):
        raise KeyError("bug")

    monkeypatch.setattr(http_probe, "probe", broken)
    assert check_due_endpoints() == 1
    assert check_due_endpoints() == 0
    assert db.query(EndpointCheck).count() == 0


def test_blocked_users_are_not_checked(visitor, db, answers):
    add(visitor)
    db.query(User).update({"is_blocked": True})
    db.commit()
    assert check_due_endpoints() == 0


def test_flapping_does_not_flood(visitor, db, answers):
    add(visitor)
    url = "https://api.example.com/health"
    for _ in range(MAX_ALERTS_PER_DAY):
        answers[url] = BAD
        check(db, 2)
        answers[url] = GOOD
        check(db)
    assert db.query(Alert).count() == MAX_ALERTS_PER_DAY


def test_slower_answers_before_an_outage_are_evidence(visitor, db, answers):
    endpoint_id = add(visitor)
    db.add_all(
        EndpointCheck(
            endpoint_id=endpoint_id,
            checked_at=now() - timedelta(minutes=60 - i),
            status_code=200,
            response_ms=100 if i < 50 else 2000
        )
        for i in range(55)
    )
    db.commit()
    answers["https://api.example.com/health"] = DARK
    check(db, 2)
    evidence = show(visitor, endpoint_id)["outage"]["evidence"]
    assert "2000 ms" in evidence and "100 ms" in evidence


def test_history_is_short_and_old_checks_are_deleted(visitor, db):
    endpoint_id = add(visitor)
    db.add_all(
        EndpointCheck(
            endpoint_id=endpoint_id,
            checked_at=now() - timedelta(hours=i),
            response_ms=100
        )
        for i in range(24 * 40)
    )
    db.commit()
    assert len(show(visitor, endpoint_id, "month")["history"]) <= 145
    delete_old_data(db)
    assert db.query(EndpointCheck).count() == 24 * 30


def test_every_problem_has_an_explanation():
    for problem in PROBLEMS:
        assert all(explain(problem, None))
    for status in (400, 401, 403, 404, 418, 429, 500, 501, 502, 503, 504, 520):
        cause, advice = explain("STATUS", status)
        assert str(status) in cause and advice


