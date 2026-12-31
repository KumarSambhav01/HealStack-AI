import importlib.util
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from backend.app.healing.auto_healer import heal_open_incidents
from backend.app.models.computer import Computer
from backend.app.models.incident import Incident
from backend.app.models.monitoring_metric import MonitoringMetric
from backend.app.services.computer_service import check_computers
from backend.app.services.settings_service import set_automatic_healing

COMPUTERS = "/api/v1/computers/"
READINGS = "/api/v1/agent/readings"
LONG_AGO = datetime.now(timezone.utc) - timedelta(days=1)


def add(client, name="Server"):
    response = client.post(COMPUTERS, json={"name": name})
    assert response.status_code == 201
    return response.json()


def send(client, token, cpu=10, memory=50, disk=40, **more):
    return client.post(
        READINGS,
        json={
            "cpu_usage": cpu, "memory_usage": memory, "disk_usage": disk,
            **more
        },
        headers={"Authorization": f"Bearer {token}"}
    )


def test_the_local_computer_is_always_there(client):
    listing = client.get(COMPUTERS).json()
    assert [(c["name"], c["is_local"]) for c in listing] == [
        ("This computer", True)
    ]
    assert client.delete(f"{COMPUTERS}1").status_code == 409


def test_add_watch_and_remove(client, anonymous, db):
    server = add(client)
    assert client.post(
        COMPUTERS, json={"name": "Server"}
    ).status_code == 409
    assert db.get(Computer, server["id"]).token_hash != server["token"]
    assert client.get(COMPUTERS).json()[1]["is_online"] is False

    assert send(anonymous, server["token"], cpu=33).status_code == 204
    listed = client.get(COMPUTERS).json()[1]
    assert listed["is_online"] is True
    assert listed["latest_metric"]["cpu_usage"] == 33

    url = f"{COMPUTERS}{server['id']}"
    assert client.delete(url).status_code == 204
    assert client.delete(url).status_code == 404
    assert send(anonymous, server["token"]).status_code == 401
    assert db.query(MonitoringMetric).count() == 0


def test_readings_are_kept_apart(client, anonymous, set_usage):
    server = add(client)
    send(anonymous, server["token"], cpu=77)
    history = "/api/v1/monitoring/history"
    assert client.get(history).json() == []
    other = client.get(history, params={"computer_id": server["id"]}).json()
    assert [row["cpu_usage"] for row in other] == [77]


def test_problem_on_another_computer(client, anonymous, db):
    server = add(client)
    programs = [
        {"name": "node", "percent": 12, "processes": 1},
        {"name": "java", "percent": 81, "processes": 2}
    ]
    for _ in range(3):
        send(anonymous, server["token"], cpu=97, programs_by_cpu=programs)

    incident, = client.get("/api/v1/incidents/").json()
    assert incident["computer_name"] == "Server"
    assert "Java" in incident["root_cause"]["cause"]

    for _ in range(3):
        send(anonymous, server["token"], cpu=5)
    assert client.get("/api/v1/incidents/").json()[0]["status"] == "RESOLVED"


def test_same_problem_on_two_computers(client, anonymous):
    for name in ("One", "Two"):
        send(anonymous, add(client, name)["token"], cpu=97)
    names = {i["computer_name"] for i in client.get(
        "/api/v1/incidents/").json()}
    assert names == {"One", "Two"}


def test_other_computers_are_never_healed(client, anonymous, db):
    server = add(client)
    send(anonymous, server["token"], disk=99)
    incident, = client.get("/api/v1/incidents/").json()
    assert incident["incident_type"] == "DISK"
    assert incident["healing_action"] is None

    response = client.post("/api/v1/healing/run", json={
        "incident_id": incident["id"], "action_type": "clear_temp_files"
    })
    assert response.status_code == 422
    set_automatic_healing(db, True)
    assert heal_open_incidents(db) == 0


def test_silent_computer(client, anonymous, db):
    server = add(client)
    check_computers(db, LONG_AGO)
    assert db.query(Incident).count() == 0  # its agent never started

    send(anonymous, server["token"])
    check_computers(db, LONG_AGO)
    assert db.query(Incident).count() == 0

    db.expire_all()
    db.get(Computer, server["id"]).last_seen_at = (
        datetime.now(timezone.utc) - timedelta(minutes=10)
    )
    db.commit()
    # HealStack itself was off until now, so nobody could have answered.
    check_computers(db, datetime.now(timezone.utc))
    assert db.query(Incident).count() == 0

    check_computers(db, LONG_AGO)
    check_computers(db, LONG_AGO)
    incident = db.query(Incident).one()
    assert incident.incident_type == "COMPUTER_OFFLINE"

    send(anonymous, server["token"])
    db.expire_all()
    assert db.query(Incident).one().status == "RESOLVED"


@pytest.mark.parametrize("change", [
    {"cpu_usage": 101}, {"cpu_usage": -1}, {"cpu_usage": "NaN"},
    {"command": "rm"},
    {"programs_by_cpu": [
        {"name": "x", "percent": 1, "processes": 1}] * 11},
    {"programs_by_cpu": [
        {"name": "x" * 101, "percent": 1, "processes": 1}]}
])
def test_bad_readings_are_refused(client, anonymous, db, change):
    token = add(client)["token"]
    body = {"cpu_usage": 1, "memory_usage": 1, "disk_usage": 1, **change}
    response = anonymous.post(
        READINGS, json=body, headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 422
    assert db.query(MonitoringMetric).count() == 0


@pytest.mark.parametrize("header", [
    "", "Bearer", "Bearer wrong", "Basic abc"
])
def test_unknown_agents_are_refused(anonymous, header):
    response = anonymous.post(
        READINGS,
        json={"cpu_usage": 1, "memory_usage": 1, "disk_usage": 1},
        headers={"Authorization": header}
    )
    assert response.status_code == 401


# The agent itself


@pytest.fixture
def agent():
    path = Path(__file__).parents[2] / "agent" / "healstack_agent.py"
    spec = importlib.util.spec_from_file_location("healstack_agent", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_agent_readings_are_accepted(client, anonymous, agent):
    token = add(client)["token"]
    reading = agent.take_reading()
    assert reading["programs_by_memory"]
    response = anonymous.post(
        READINGS, json=reading, headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 204, response.text


@pytest.mark.parametrize("url, token", [
    ("", "x"), ("https://x.example", ""), ("http://x.example", "x")
])
def test_agent_refuses_unsafe_settings(agent, monkeypatch, url, token):
    monkeypatch.setenv("HEALSTACK_URL", url)
    monkeypatch.setenv("HEALSTACK_TOKEN", token)
    with pytest.raises(SystemExit):
        agent.main()
