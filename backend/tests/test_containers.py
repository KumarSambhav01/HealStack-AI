import pytest

from backend.app.healing import verifier
from backend.app.healing.auto_healer import heal_open_incidents
from backend.app.models.healing_action import HealingAction
from backend.app.models.incident import Incident
from backend.app.monitoring.container_watcher import (
    ContainerWatcher,
    check_containers
)
from backend.app.services.settings_service import set_automatic_healing

KEY = {"X-API-Key": "test-key"}
HEALING = "/api/v1/healing"


@pytest.fixture(autouse=True)
def short_waits(monkeypatch):
    monkeypatch.setattr(verifier, "CONTAINER_STABLE_SECONDS", 0)
    monkeypatch.setattr(verifier, "CONTAINER_TIMEOUT_SECONDS", 1)


def incidents(db):
    db.expire_all()
    return db.query(Incident).order_by(Incident.id).all()


def heal(client, incident_id):
    return client.post(
        f"{HEALING}/run",
        json={"incident_id": incident_id, "action_type": "restart_container"},
        headers=KEY
    )


# Finding problems


@pytest.mark.parametrize("status, health, is_down", [
    ("running", None, False),
    ("running", "healthy", False),
    ("running", "starting", False),
    ("restarting", None, False),
    ("paused", None, False),
    ("running", "unhealthy", True),
    ("exited", None, True),
    ("dead", None, True),
    ("created", None, True),
])
def test_what_counts_as_down(db, fake_docker, status, health, is_down):
    fake_docker.add("web", health=health).set(status)
    check_containers(db)
    assert bool(incidents(db)) is is_down


def test_each_container_has_its_own_incident(db, fake_docker):
    web, api = fake_docker.add("web"), fake_docker.add("api")
    web.kill()
    api.kill()
    check_containers(db)
    check_containers(db)
    assert {i.target for i in incidents(db)} == {"web", "api"}
    assert len(incidents(db)) == 2
    assert "137" in incidents(db)[0].description

    web.set("running")  # someone started it by hand
    check_containers(db)
    assert {i.target: i.status for i in incidents(db)} == {
        "web": "RESOLVED", "api": "OPEN"
    }


def test_containers_without_the_label_are_ignored(db, client, fake_docker):
    fake_docker.add("astraquant-redis", managed=False).kill()
    fake_docker.add("web")
    check_containers(db)
    assert incidents(db) == []

    listing = client.get("/api/v1/containers/").json()
    assert [c["name"] for c in listing["managed"]] == ["web"]
    assert listing["other_count"] == 1


def test_incident_of_a_removed_container_is_closed(db, fake_docker):
    fake_docker.add("web").kill()
    check_containers(db)
    fake_docker.all.clear()
    check_containers(db)
    assert incidents(db)[0].status == "CLOSED"


def test_nothing_changes_while_docker_is_off(db, client, fake_docker):
    fake_docker.add("web").kill()
    check_containers(db)
    fake_docker.is_running = False
    ContainerWatcher._run_cycle()
    assert incidents(db)[0].status == "OPEN"
    listing = client.get("/api/v1/containers/").json()
    assert listing["docker_available"] is False


# Healing


@pytest.mark.parametrize("health", [None, "unhealthy"])
def test_restart_is_verified(db, client, fake_docker, health):
    web = fake_docker.add("web", health=health)
    if health is None:
        web.kill()
    check_containers(db)

    result = heal(client, incidents(db)[0].id).json()
    assert result["status"] == "SUCCEEDED"
    assert result["verification_status"] == "RECOVERED"
    assert result["triggered_by"] == "MANUAL"
    assert web.restarts == 1
    assert incidents(db)[0].status == "RESOLVED"


def test_container_that_crashes_again_is_not_fixed(db, client, fake_docker):
    web = fake_docker.add("web")
    web.works_after_restart = False
    web.kill()
    check_containers(db)

    result = heal(client, incidents(db)[0].id).json()
    assert result["verification_status"] == "NOT_RECOVERED"
    assert "exit code 1" in result["logs"]
    assert incidents(db)[0].status == "OPEN"


def test_label_is_checked_again_before_restarting(db, client, fake_docker):
    web = fake_docker.add("web")
    web.kill()
    check_containers(db)
    web.managed = False

    result = heal(client, incidents(db)[0].id).json()
    assert result["status"] == "FAILED"
    assert web.restarts == 0


def test_healing_while_docker_is_off_fails_cleanly(db, client, fake_docker):
    fake_docker.add("web").kill()
    check_containers(db)
    fake_docker.is_running = False
    result = heal(client, incidents(db)[0].id).json()
    assert result["status"] == "FAILED"
    assert "Docker" in result["error_message"]


def test_crash_scenario(db, client, fake_docker):
    url = f"{HEALING}/scenarios/container"
    response = client.post(url, headers=KEY)
    assert response.status_code == 409
    assert "docker compose up" in response.json()["detail"]

    demo = fake_docker.add("healstack_demo")
    assert client.post(url, headers=KEY).status_code == 200
    assert demo.attrs["State"]["Status"] == "exited"
    assert client.post(url, headers=KEY).status_code == 409

    fake_docker.is_running = False
    assert client.post(url, headers=KEY).status_code == 409


# Automatic healing


def test_automatic_healing_is_off_until_turned_on(db, client, fake_docker):
    web = fake_docker.add("web")
    web.kill()
    check_containers(db)
    assert client.get(f"{HEALING}/summary").json()["automatic"] is False
    assert heal_open_incidents(db) == 0

    url = f"{HEALING}/settings"
    assert client.put(url, json={"automatic": True}).status_code == 401
    assert client.put(
        url, json={"automatic": True}, headers=KEY
    ).status_code == 200

    db.rollback()
    assert heal_open_incidents(db) == 1
    assert web.restarts == 1
    assert db.query(HealingAction).one().triggered_by == "AUTOMATIC"

    summary = client.get(f"{HEALING}/summary").json()
    assert summary["automatic"] is True
    assert (summary["fixed"], summary["not_fixed"]) == (1, 0)
    assert summary["average_recovery_seconds"] >= 0


def test_automatic_healing_waits_and_then_gives_up(
    db, fake_docker, run_sql
):
    web = fake_docker.add("web")
    web.works_after_restart = False
    web.kill()
    check_containers(db)
    set_automatic_healing(db, True)

    def later(minutes):
        run_sql(
            "UPDATE healing_actions SET completed_at = "
            f"completed_at - interval '{minutes} minutes'"
        )

    assert heal_open_incidents(db) == 1
    assert heal_open_incidents(db) == 0  # too soon
    later(1.1)
    assert heal_open_incidents(db) == 1
    later(1.1)
    assert heal_open_incidents(db) == 0  # now it waits two minutes
    later(1)
    assert heal_open_incidents(db) == 1
    later(60)
    assert heal_open_incidents(db) == 0  # three failures: needs a person
    assert web.restarts == 3


def test_automatic_healing_waits_for_docker(db, fake_docker):
    web = fake_docker.add("web")
    web.kill()
    check_containers(db)
    set_automatic_healing(db, True)

    fake_docker.is_running = False
    assert heal_open_incidents(db) == 0
    assert db.query(HealingAction).count() == 0

    fake_docker.is_running = True
    assert heal_open_incidents(db) == 1
    assert incidents(db)[0].status == "RESOLVED"


def test_automatic_healing_skips_what_it_cannot_fix(db):
    for incident_type in ("CPU", "MANUAL", "SERVICE_DOWN"):
        db.add(Incident(
            title="x", severity="LOW", incident_type=incident_type
        ))
    db.commit()
    set_automatic_healing(db, True)
    assert heal_open_incidents(db) == 0


def test_summary_without_any_healing(client):
    assert client.get(f"{HEALING}/summary").json() == {
        "automatic": False,
        "fixed": 0,
        "not_fixed": 0,
        "average_recovery_seconds": None
    }
