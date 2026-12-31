from datetime import datetime, timedelta, timezone

import pytest
import requests

from backend.app.core.clock import utc_now
from backend.app.core.config import settings
from backend.app.healing.actions import ACTIONS, Action
from backend.app.models.alert import Alert
from backend.app.models.incident import Incident
from backend.app.models.monitoring_metric import MonitoringMetric
from backend.app.monitoring.cleaner import delete_old_data
from backend.app.services import alert_service
from backend.app.services.alert_service import MAX_ATTEMPTS, send_pending_alerts
from backend.app.services.incident_service import report_incident

SYSTEM = "/api/v1/system/"


class Answer:
    def __init__(self, status_code=200, description="ok"):
        self.status_code = status_code
        self._description = description

    def json(self):
        return {"description": self._description}


@pytest.fixture
def telegram(monkeypatch):
    monkeypatch.setattr(settings, "TELEGRAM_BOT_TOKEN", "123:secret")
    monkeypatch.setattr(settings, "TELEGRAM_CHAT_ID", "42")
    sent = []

    def post(url, json, timeout):
        sent.append((url, json))
        return Answer()

    monkeypatch.setattr(alert_service.requests, "post", post)
    return sent


@pytest.fixture
def mailbox(monkeypatch):
    monkeypatch.setattr(settings, "SMTP_HOST", "mail.example")
    monkeypatch.setattr(settings, "SMTP_USER", "me@mail.example")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "mail-secret")
    monkeypatch.setattr(settings, "ALERT_EMAIL_TO", "me@home.example")
    log = []

    class Server:
        def __init__(self, host, port, timeout):
            log.append(("connect", host, port))

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def starttls(self, context):
            log.append(("starttls",))

        def login(self, user, password):
            log.append(("login", user))

        def send_message(self, message):
            log.append(("message", message))

    monkeypatch.setattr(alert_service.smtplib, "SMTP", Server)
    return log


def problem(db, incident_type="SERVICE_DOWN"):
    incident, _ = report_incident(db, {
        "incident_type": incident_type, "title": "It is down",
        "description": "Details here", "severity": "HIGH"
    })
    return incident


def test_nothing_is_stored_without_a_channel(client, db):
    problem(db)
    assert db.query(Alert).count() == 0
    assert client.post(f"{SYSTEM}alerts/test").status_code == 409


def test_one_alert_per_incident(db, telegram):
    incident = problem(db)
    problem(db)  # still the same problem
    assert send_pending_alerts(db) == 1
    assert send_pending_alerts(db) == 0

    (url, message), = telegram
    assert url.endswith("/bot123:secret/sendMessage")
    assert message["chat_id"] == "42"
    assert "New incident: It is down" in message["text"]
    assert "Likely cause: It was created as a test." in message["text"]
    assert f"/incidents/{incident.id}" in message["text"]


def test_email_is_encrypted_before_the_password(db, mailbox):
    problem(db)
    assert send_pending_alerts(db) == 1
    assert [entry[0] for entry in mailbox] == [
        "connect", "starttls", "login", "message"
    ]
    message = mailbox[-1][1]
    assert message["To"] == "me@home.example"
    assert message["Subject"] == "[HealStack] New incident: It is down"
    assert "Details here" in message.get_content()


def test_line_break_in_a_title_is_harmless(db, mailbox):
    report_incident(db, {
        "incident_type": "SERVICE_DOWN", "severity": "HIGH",
        "title": "Down\r\nBcc: everyone@example.com", "description": ""
    })
    assert send_pending_alerts(db) == 1
    assert mailbox[-1][1]["Bcc"] is None


def test_channels_fail_independently(db, telegram, mailbox, monkeypatch):
    def broken(url, json, timeout):
        raise requests.ConnectionError(f"no route to {url}")

    monkeypatch.setattr(alert_service.requests, "post", broken)
    problem(db)
    assert send_pending_alerts(db) == 1
    states = {a.channel: a.status for a in db.query(Alert)}
    assert states == {"EMAIL": "SENT", "TELEGRAM": "PENDING"}

    error = db.query(Alert).filter_by(channel="TELEGRAM").one().error
    assert "secret" not in error and "***" in error


def test_retries_and_then_gives_up(db, telegram, monkeypatch):
    monkeypatch.setattr(
        alert_service.requests, "post",
        lambda *args, **kwargs: Answer(400, "chat not found")
    )
    problem(db)
    for attempt in range(1, MAX_ATTEMPTS + 1):
        send_pending_alerts(db)
        send_pending_alerts(db)  # too early, does nothing
        alert = db.query(Alert).one()
        assert alert.attempts == attempt
        alert.next_attempt_at = (
            datetime.now(timezone.utc) - timedelta(seconds=1)
        )
        db.commit()
    assert alert.status == "FAILED"
    assert "chat not found" in alert.error


def heal(client, incident_id):
    return client.post("/api/v1/healing/run", json={
        "incident_id": incident_id, "action_type": "clear_temp_files"
    })


def test_healing_results_are_reported(client, db, telegram, monkeypatch):
    def broken(run):
        raise OSError("disk unplugged")

    working = ACTIONS["clear_temp_files"]
    monkeypatch.setitem(ACTIONS, "clear_temp_files", Action(broken))
    incident_id = problem(db, "TEMP_FILES").id
    for _ in range(3):
        heal(client, incident_id)

    subjects = [a.subject for a in db.query(Alert).order_by(Alert.id)]
    assert subjects == ["New incident: It is down"] + [
        "Healing did not help: It is down"
    ] * 3
    bodies = [a.body for a in db.query(Alert).order_by(Alert.id)]
    assert ["needs a person" in body for body in bodies] == [
        False, False, False, True
    ]

    db.query(Incident).update({"status": "CLOSED"})
    db.commit()
    monkeypatch.setitem(ACTIONS, "clear_temp_files", working)
    heal(client, problem(db, "TEMP_FILES").id)
    last = db.query(Alert).order_by(Alert.id.desc()).first()
    assert last.subject == "Fixed: It is down"


def test_test_button(client, telegram):
    assert client.post(f"{SYSTEM}alerts/test").json() == {"TELEGRAM": ""}
    state = client.get(SYSTEM).json()
    assert state["alert_channels"] == ["TELEGRAM"]
    assert "secret" not in str(state)


def test_old_readings_are_deleted(db):
    for days in (0, 89, 91, 400):
        db.add(MonitoringMetric(
            cpu_usage=days / 10, memory_usage=1, disk_usage=1,
            created_at=utc_now() - timedelta(days=days)
        ))
    problem(db)
    delete_old_data(db)
    left = {row.cpu_usage for row in db.query(MonitoringMetric)}
    assert left == {0, 8.9}
    assert db.query(Incident).count() == 1
