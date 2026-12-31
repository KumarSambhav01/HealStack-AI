from datetime import datetime, timedelta

import pytest

from backend.app.ai_engine import root_cause
from backend.app.core.clock import utc_now
from backend.app.models.anomaly import Anomaly
from backend.app.models.incident import Incident
from backend.app.models.monitoring_metric import MonitoringMetric
from backend.app.monitoring import watchdog
from backend.app.monitoring.container_watcher import check_containers
from backend.app.monitoring.monitoring_service import MonitoringService
from backend.app.monitoring.process_snapshot import (
    ProgramUsage,
    programs_by_cpu,
    programs_by_memory
)
from backend.app.monitoring.scheduler import MonitoringScheduler
from backend.app.services.incident_service import report_incident

KEY = {"X-API-Key": "test-key"}


@pytest.fixture
def programs(monkeypatch):
    """Pretend these programs are running."""

    def _set(*usage):
        found = [ProgramUsage(name, percent, 1) for name, percent in usage]
        for function in ("programs_by_cpu", "programs_by_memory"):
            monkeypatch.setattr(root_cause, function, lambda: found)

    _set()
    return _set


def add_readings(db, cpu_values):
    now = utc_now()
    count = len(cpu_values)
    for i, cpu in enumerate(cpu_values):
        db.add(MonitoringMetric(
            cpu_usage=cpu, memory_usage=50, disk_usage=40,
            created_at=now - timedelta(minutes=count - i)
        ))
    db.commit()


def report(db, incident_type, target=None):
    incident, _ = report_incident(db, {
        "incident_type": incident_type, "target": target,
        "title": f"{incident_type} test", "severity": "HIGH",
        "description": ""
    })
    return incident.root_cause


# CPU and memory


@pytest.mark.parametrize("usage, cause, confidence", [
    ([("chrome", 70), ("code", 10)], "Chrome is using most", "HIGH"),
    ([("chrome", 30), ("code", 28), ("java", 27)], "biggest of several",
     "MEDIUM"),
    ([(f"app{i}", 9) for i in range(10)], "Many programs", "MEDIUM"),
    ([("chrome", 5)], "short burst", "LOW"),
])
def test_cpu_cause(db, programs, usage, cause, confidence):
    programs(*usage)
    found = report(db, "CPU")
    assert cause in found.cause
    assert found.confidence == confidence


@pytest.mark.parametrize("values, expected", [
    ([5] * 10 + [95], "jumped suddenly from 5% to 95%"),
    ([10] * 6 + [40, 60, 75, 85, 92], "climbed step by step"),
    ([90] * 11, "most of the last hour"),
])
def test_cpu_evidence_describes_the_change(db, programs, values, expected):
    programs(("chrome", 70))
    add_readings(db, values)
    assert any(expected in line for line in report(db, "CPU").evidence)


@pytest.mark.parametrize("percent, confidence", [(45, "HIGH"), (12, "MEDIUM")])
def test_memory_cause(db, programs, percent, confidence):
    programs(("chrome", percent), ("code", 5))
    found = report(db, "MEMORY")
    assert "Chrome" in found.cause
    assert found.confidence == confidence


def test_real_programs_can_be_read():
    for ranking in (programs_by_cpu(0.1), programs_by_memory()):
        assert ranking
        percents = [program.percent for program in ranking]
        assert percents == sorted(percents, reverse=True)
        assert "HealStack itself" in [program.name for program in ranking]


def test_a_failed_search_does_not_stop_the_incident(db, monkeypatch):
    def broken():
        raise RuntimeError("no access")

    monkeypatch.setattr(root_cause, "programs_by_cpu", broken)
    assert report(db, "CPU") is None
    assert db.query(Incident).count() == 1


# Containers


@pytest.mark.parametrize("exit_code, out_of_memory, cause", [
    (137, True, "more memory than Docker allowed"),
    (137, False, "killed from outside"),
    (1, False, "ended with an error"),
    (127, False, "does not exist in the image"),
    (0, False, "stopped normally"),
])
def test_container_cause(db, fake_docker, exit_code, out_of_memory, cause):
    web = fake_docker.add("web")
    web.set("exited", exit_code)
    web.attrs["State"]["OOMKilled"] = out_of_memory
    check_containers(db)
    assert cause in db.query(Incident).one().root_cause.cause


def test_failing_health_check_shows_its_answer(db, fake_docker):
    web = fake_docker.add("web", health="unhealthy")
    web.attrs["State"]["Health"]["Log"] = [{"Output": "404 Not Found\n"}]
    check_containers(db)
    found = db.query(Incident).one().root_cause
    assert "health check" in found.cause
    assert "404 Not Found" in found.evidence[0]


def test_repeated_crashes_are_counted(db, fake_docker):
    web = fake_docker.add("web")
    for _ in range(3):
        web.kill()
        check_containers(db)
        web.set("running")
        check_containers(db)
    last = db.query(Incident).order_by(Incident.id.desc()).first()
    assert any("2 times" in line for line in last.root_cause.evidence)


# The other types


def test_temp_folder_filled_by_the_test(client):
    client.post("/api/v1/healing/scenarios/temp-files", headers=KEY)
    found = client.get("/api/v1/incidents/").json()[0]["root_cause"]
    assert "test" in found["cause"]
    assert found["confidence"] == "HIGH"


def test_monitoring_cause(db, monkeypatch):
    assert "was stopped" in report(db, "MONITOR_STALLED").cause

    db.query(Incident).delete()
    db.commit()
    monkeypatch.setattr(
        MonitoringScheduler, "is_running", classmethod(lambda cls: True)
    )
    monkeypatch.setattr(MonitoringScheduler, "last_error", "OSError: sensor")
    found = report(db, "MONITOR_STALLED")
    assert "fails with an error" in found.cause
    assert "sensor" in found.evidence[0]


def test_connected_events_are_mentioned(db, programs):
    programs(("chrome", 70))
    report(db, "SERVICE_DOWN")
    add_readings(db, [95])
    db.add(Anomaly(
        metric_id=db.query(MonitoringMetric.id).scalar(),
        metric_type="cpu_usage", metric_value=95, typical_value=8,
        anomaly_score=0.8, status="detected"
    ))
    db.commit()
    evidence = " ".join(report(db, "CPU").evidence)
    assert "SERVICE_DOWN test" in evidence
    assert "CPU at 95%, where 8% is typical" in evidence


def test_only_new_incidents_are_analysed(db, programs):
    programs(("chrome", 70))
    report(db, "CPU")
    programs(("java", 70))
    assert "Chrome" in report(db, "CPU").cause


# The timeline


def test_timeline_tells_the_story_in_order(client, db):
    client.post("/api/v1/healing/scenarios/temp-files", headers=KEY)
    incident_id = client.get("/api/v1/incidents/").json()[0]["id"]
    client.post(
        "/api/v1/healing/run", headers=KEY,
        json={"incident_id": incident_id, "action_type": "clear_temp_files"}
    )
    url = f"/api/v1/incidents/{incident_id}/timeline"
    assert [event["kind"] for event in client.get(url).json()] == [
        "OPENED", "HEALING_STARTED", "HEALING_FIXED", "RESOLVED"
    ]
    assert client.get("/api/v1/incidents/999/timeline").status_code == 404


def test_deleting_an_incident_deletes_its_cause(client, db):
    incident_id = report(db, "SERVICE_DOWN").incident_id
    assert client.delete(f"/api/v1/incidents/{incident_id}").status_code == 200


# After the computer was asleep


def test_waking_up_is_not_a_stall(db, monkeypatch):
    add_readings(db, [5])
    db.query(MonitoringMetric).update(
        {"created_at": utc_now() - timedelta(hours=8)}
    )
    db.commit()
    dog = watchdog.MonitoringWatchdog
    monkeypatch.setattr(
        dog, "_watching_since", utc_now() - timedelta(hours=9)
    )
    monkeypatch.setattr(
        dog, "_last_cycle", utc_now() - timedelta(hours=8)
    )
    dog._run_cycle()
    assert db.query(Incident).count() == 0


def test_cycle_survives_a_broken_detector(db, set_usage, monkeypatch):
    def broken(db):
        raise RuntimeError("model failed")

    monkeypatch.setattr(
        "backend.app.monitoring.monitoring_service.run_anomaly_detection",
        broken
    )
    set_usage()
    assert MonitoringService.run_monitoring_cycle(db)["metrics_saved"]
