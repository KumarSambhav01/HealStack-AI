import os
import sys
import threading
import time
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError

from backend.app.core.config import settings
from backend.app.core.database import SessionLocal
from backend.app.core.clock import utc_now
from backend.app.healing import temp_files
from backend.app.healing.actions import ACTIONS, Action
from backend.app.main import app
from backend.app.models.healing_action import HealingAction
from backend.app.models.incident import Incident
from backend.app.models.monitoring_metric import MonitoringMetric
from backend.app.monitoring.metrics_collector import MetricsCollector
from backend.app.monitoring.scheduler import MonitoringScheduler
from backend.app.monitoring.watchdog import check_monitoring
from backend.app.services.healing_service import recover_interrupted_actions

KEY = {"X-API-Key": "test-key"}
RUN = "/api/v1/healing/run"
HISTORY = "/api/v1/healing/history"


def add_incident(db, incident_type, status="OPEN"):
    incident = Incident(
        title=f"{incident_type} test",
        severity="HIGH",
        incident_type=incident_type,
        status=status
    )
    db.add(incident)
    db.commit()
    return incident.id


def add_file(folder, name, size_mb=1, age_hours=2):
    path = folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\0" * int(size_mb * 1024 * 1024))
    then = time.time() - age_hours * 3600
    os.utime(path, (then, then))
    return path


def heal(client, incident_id, action="clear_temp_files", headers=KEY):
    return client.post(
        RUN,
        json={"incident_id": incident_id, "action_type": action},
        headers=headers
    )


def status_of(client, incident_id):
    return client.get(f"/api/v1/incidents/{incident_id}").json()["status"]


def replace_action(monkeypatch, name, function):
    monkeypatch.setitem(ACTIONS, name, Action(function))


# The complete story


def test_full_temp_folder_is_detected_healed_and_verified(client, temp_dir):
    response = client.post("/api/v1/healing/scenarios/temp-files", headers=KEY)
    assert response.status_code == 200
    assert temp_files.folder_size_mb() > settings.TEMP_FOLDER_LIMIT_MB

    incident = client.get("/api/v1/incidents/").json()[0]
    assert incident["incident_type"] == "TEMP_FILES"
    assert incident["healing_action"] == "clear_temp_files"

    result = heal(client, incident["id"])
    assert result.status_code == 201
    assert result.json()["status"] == "SUCCEEDED"
    assert result.json()["verification_status"] == "RECOVERED"
    assert list(temp_dir.iterdir()) == []

    after = client.get(f"/api/v1/incidents/{incident['id']}").json()
    assert after["status"] == "RESOLVED"
    assert after["resolved_at"] is not None

    history = client.get(HISTORY).json()
    assert [row["incident_id"] for row in history] == [incident["id"]]
    assert history[0]["completed_at"] >= history[0]["started_at"]


# Honest results


def test_action_that_did_not_help_leaves_the_incident_open(client, db, temp_dir):
    add_file(temp_dir, "in-use.tmp", settings.TEMP_FOLDER_LIMIT_MB + 1, 0)
    incident_id = add_incident(db, "TEMP_FILES")

    result = heal(client, incident_id).json()
    assert result["status"] == "SUCCEEDED"
    assert result["verification_status"] == "NOT_RECOVERED"
    assert "Kept 1" in result["logs"]
    assert status_of(client, incident_id) == "OPEN"


@pytest.mark.parametrize("disk, verification, status", [
    (60, "RECOVERED", "RESOLVED"),
    (95, "NOT_RECOVERED", "OPEN"),
])
def test_disk_is_measured_again(
    client, db, set_usage, disk, verification, status
):
    set_usage(disk=disk)
    incident_id = add_incident(db, "DISK")
    result = heal(client, incident_id).json()
    assert result["verification_status"] == verification
    assert status_of(client, incident_id) == status


def test_simulated_action_never_resolves(client, db):
    incident_id = add_incident(db, "SERVICE_DOWN")
    result = heal(client, incident_id, "restart_service").json()
    assert result["is_simulated"] is True
    assert result["verification_status"] == "SKIPPED"
    assert status_of(client, incident_id) == "OPEN"


def test_failed_action_is_recorded(client, db, monkeypatch):
    def broken(run):
        run.log("Started")
        raise OSError("disk unplugged")

    replace_action(monkeypatch, "clear_temp_files", broken)
    incident_id = add_incident(db, "TEMP_FILES")

    response = heal(client, incident_id)
    assert response.status_code == 201
    assert response.json()["status"] == "FAILED"
    assert response.json()["error_message"] == "disk unplugged"
    assert response.json()["logs"] == "Started"
    assert status_of(client, incident_id) == "OPEN"


def test_action_that_takes_too_long_is_stopped(
    client, db, temp_dir, monkeypatch
):
    monkeypatch.setattr(settings, "HEALING_TIMEOUT_SECONDS", 0)
    path = add_file(temp_dir, "old.tmp")
    result = heal(client, add_incident(db, "TEMP_FILES")).json()
    assert result["status"] == "FAILED"
    assert "Stopped after" in result["error_message"]
    assert path.exists()


def test_gives_up_after_three_failures(client, db, monkeypatch):
    def broken(run):
        raise RuntimeError("no")

    replace_action(monkeypatch, "clear_temp_files", broken)
    incident_id = add_incident(db, "TEMP_FILES")
    codes = [heal(client, incident_id).status_code for _ in range(4)]
    assert codes == [201, 201, 201, 409]


# Refused requests


@pytest.mark.parametrize("headers", [{}, {"X-API-Key": "wrong"}])
def test_key_is_required(client, db, headers):
    incident_id = add_incident(db, "TEMP_FILES")
    assert heal(client, incident_id, headers=headers).status_code == 401
    scenario = "/api/v1/healing/scenarios/service"
    assert client.post(scenario, headers=headers).status_code == 401
    assert client.get(HISTORY).json() == []


def test_healing_is_off_without_a_configured_key(client, db, monkeypatch):
    monkeypatch.setattr(settings, "HEALING_API_KEY", "")
    incident_id = add_incident(db, "TEMP_FILES")
    assert heal(client, incident_id, headers={"X-API-Key": ""}).status_code == 503


@pytest.mark.parametrize("incident_type", ["CPU", "MEMORY", "MANUAL"])
def test_incidents_without_a_safe_action_are_refused(client, db, incident_type):
    assert heal(client, add_incident(db, incident_type)).status_code == 422


@pytest.mark.parametrize("change", [
    {"action_type": "rm -rf /"},
    {"path": "C:/Windows"},
])
def test_unknown_input_is_refused(client, db, change):
    body = {
        "incident_id": add_incident(db, "TEMP_FILES"),
        "action_type": "clear_temp_files",
        **change
    }
    assert client.post(RUN, json=body, headers=KEY).status_code == 422
    assert client.get(HISTORY).json() == []


def test_missing_and_finished_incidents_are_refused(client, db):
    assert heal(client, 9999).status_code == 404
    for status in ("RESOLVED", "CLOSED", "HEALING"):
        incident_id = add_incident(db, "TEMP_FILES", status)
        assert heal(client, incident_id).status_code == 409


def test_two_requests_at_once_run_only_once(client, db, monkeypatch):
    started, finish = threading.Event(), threading.Event()
    runs = []

    def slow(run):
        runs.append(1)
        started.set()
        finish.wait(10)

    replace_action(monkeypatch, "clear_temp_files", slow)
    first = add_incident(db, "TEMP_FILES")
    other = add_incident(db, "DISK")
    codes = []

    thread = threading.Thread(
        target=lambda: codes.append(heal(client, first).status_code)
    )
    thread.start()
    assert started.wait(10)

    # The same incident, and the same action for another incident.
    assert heal(client, first).status_code == 409
    assert heal(client, other).status_code == 409
    # It can't be edited while it is being healed either.
    url = f"/api/v1/incidents/{first}"
    assert client.put(url, json={"status": "CLOSED"}).status_code == 409

    finish.set()
    thread.join()
    assert codes == [201]
    assert runs == [1]


def test_exactly_simultaneous_requests(client, db):
    incident_id = add_incident(db, "SERVICE_DOWN")
    barrier = threading.Barrier(5)
    codes = []

    def send():
        barrier.wait()
        codes.append(heal(client, incident_id, "restart_service").status_code)

    threads = [threading.Thread(target=send) for _ in range(5)]
    [t.start() for t in threads]
    [t.join() for t in threads]

    # A simulated run reopens the incident, so a late request may run after
    # an early one. None may crash, and every success has one record.
    assert set(codes) <= {201, 409}
    assert codes.count(201) == len(client.get(HISTORY).json())


# The database


def test_database_refuses_two_unfinished_attempts(db):
    incident_id = add_incident(db, "TEMP_FILES")
    for action in ("clear_temp_files", "restart_monitor"):
        db.add(HealingAction(
            incident_id=incident_id, action_type=action, is_simulated=False
        ))
    with pytest.raises(IntegrityError):
        db.commit()


def test_incident_with_history_cannot_be_deleted(client, db):
    incident_id = add_incident(db, "SERVICE_DOWN")
    heal(client, incident_id, "restart_service")
    url = f"/api/v1/incidents/{incident_id}"
    assert client.delete(url).status_code == 409
    assert client.get(url).status_code == 200


def test_interrupted_attempt_is_cleaned_up_at_startup(client, db):
    incident_id = add_incident(db, "TEMP_FILES", "HEALING")
    db.add(HealingAction(
        incident_id=incident_id,
        action_type="clear_temp_files",
        is_simulated=False,
        status="RUNNING"
    ))
    db.commit()

    assert recover_interrupted_actions(db) == 1

    row = client.get(HISTORY, params={"status": "FAILED"}).json()[0]
    assert row["error_message"].startswith("Interrupted")
    assert status_of(client, incident_id) == "OPEN"
    assert heal(client, incident_id).status_code == 201


def test_history_filters(client, db):
    first = add_incident(db, "SERVICE_DOWN")
    second = add_incident(db, "SERVICE_DOWN")
    for incident_id in (first, second, second):
        heal(client, incident_id, "restart_service")

    def ids(**params):
        rows = client.get(HISTORY, params=params).json()
        return [row["incident_id"] for row in rows]

    assert ids() == [second, second, first]
    assert ids(incident_id=first) == [first]
    assert ids(limit=1, offset=2) == [first]
    assert ids(status="FAILED") == []
    assert client.get(HISTORY, params={"limit": 201}).status_code == 422


# Deleting files safely


def no_limit():
    pass


def test_only_old_files_are_deleted(temp_dir):
    old = add_file(temp_dir, "sub/old.tmp")
    new = add_file(temp_dir, "new.tmp", age_hours=0)
    deleted, freed, kept = temp_files.delete_old_files(3600, no_limit)
    assert (deleted, round(freed), kept) == (1, 1, 1)
    assert not old.exists()
    assert new.exists()


def make_folder_link(link, target):
    if sys.platform == "win32":
        import _winapi
        _winapi.CreateJunction(str(target), str(link))
    else:
        link.symlink_to(target, target_is_directory=True)


def test_links_to_other_folders_are_not_followed(temp_dir, tmp_path):
    important = add_file(tmp_path / "documents", "thesis.docx")
    temp_dir.mkdir()
    make_folder_link(temp_dir / "shortcut", important.parent)

    assert temp_files.folder_size_mb() == 0
    assert temp_files.delete_old_files(3600, no_limit)[0] == 0
    assert important.exists()


def test_temp_folder_that_is_a_link_is_refused(temp_dir, tmp_path):
    important = add_file(tmp_path / "documents", "thesis.docx")
    make_folder_link(temp_dir, important.parent)
    with pytest.raises(RuntimeError):
        temp_files.delete_old_files(3600, no_limit)
    assert important.exists()


# Watching the monitoring loop


def add_metric(db, minutes_ago):
    db.add(MonitoringMetric(
        cpu_usage=1, memory_usage=1, disk_usage=1,
        created_at=utc_now() - timedelta(minutes=minutes_ago)
    ))
    db.commit()


def test_watchdog(db):
    long_ago = utc_now() - timedelta(hours=1)

    add_metric(db, 10)
    # The backend has only just started: not a stall.
    check_monitoring(db, utc_now())
    assert db.query(Incident).count() == 0

    check_monitoring(db, long_ago)
    check_monitoring(db, long_ago)
    incident = db.query(Incident).one()
    assert incident.incident_type == "MONITOR_STALLED"

    add_metric(db, 0)
    check_monitoring(db, long_ago)
    db.refresh(incident)
    assert incident.status == "RESOLVED"


def test_paused_monitoring_is_really_restarted(db, set_usage):
    set_usage()

    # As a context manager, so the real background loops run.
    with TestClient(app) as client:
        for _ in range(50):
            if db.query(MonitoringMetric).count():
                break
            db.rollback()
            time.sleep(0.1)

        url = "/api/v1/healing/scenarios/monitoring"
        assert client.post(url, headers=KEY).status_code == 200
        assert MonitoringScheduler._task is None

        incident_id = add_incident(db, "MONITOR_STALLED")
        result = heal(client, incident_id, "restart_monitor").json()

        assert result["verification_status"] == "RECOVERED", result
        assert MonitoringScheduler._task is not None
        assert status_of(client, incident_id) == "RESOLVED"


def test_restart_without_new_readings_is_not_a_recovery(
    db, set_usage, monkeypatch
):
    monkeypatch.setattr(
        "backend.app.healing.verifier.NEW_METRIC_TIMEOUT_SECONDS", 1
    )
    set_usage()

    with TestClient(app) as client:
        time.sleep(0.5)

        def broken():
            raise OSError("sensor failed")

        monkeypatch.setattr(
            MetricsCollector, "collect_metrics", staticmethod(broken)
        )
        incident_id = add_incident(db, "MONITOR_STALLED")
        result = heal(client, incident_id, "restart_monitor").json()
        assert result["status"] == "SUCCEEDED"
        assert result["verification_status"] == "NOT_RECOVERED"
        assert status_of(client, incident_id) == "OPEN"


# Incidents that lasted while the backend was off


def utc(value):
    return value.replace(tzinfo=timezone.utc)


def test_time_with_the_backend_off_is_marked(client, db):
    now = utc_now()
    for minutes in (300, 299, 298, 60, 59, 58, 57):
        add_metric(db, minutes)

    def add(start, end):
        incident = Incident(
            title="CPU", severity="HIGH", incident_type="CPU",
            status="RESOLVED",
            created_at=utc(now - timedelta(minutes=start)),
            resolved_at=utc(now - timedelta(minutes=end))
        )
        db.add(incident)
        db.commit()
        return incident.id

    across_the_gap, while_running = add(298.5, 58), add(59.5, 57)
    marked = {
        row["id"]: row["includes_downtime"]
        for row in client.get("/api/v1/incidents/").json()
    }
    assert marked == {across_the_gap: True, while_running: False}


def test_setup_script_keeps_other_settings(tmp_path, monkeypatch, capsys):
    import importlib.util
    from pathlib import Path

    script = Path(__file__).parents[2] / "scripts" / "create_healing_key.py"
    spec = importlib.util.spec_from_file_location("create_healing_key", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    backend, frontend = tmp_path / ".env", tmp_path / ".env.local"
    backend.write_text("A=1\nHEALING_API_KEY=\nB=2")
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(module, "FILES", [backend, frontend])

    module.main()
    first = backend.read_text()
    module.main()

    lines = first.splitlines()
    assert lines[0] == "A=1" and lines[2] == "B=2"
    assert len(lines[1]) > 40
    assert backend.read_text() == first
    assert frontend.read_text() == lines[1] + "\n"
    assert lines[1].split("=", 1)[1] not in capsys.readouterr().out
