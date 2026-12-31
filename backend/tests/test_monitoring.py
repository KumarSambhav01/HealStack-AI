import asyncio
import time

import pytest

from backend.app.models.incident import Incident
from backend.app.models.monitoring_metric import MonitoringMetric
from backend.app.monitoring.health_checker import HealthChecker
from backend.app.monitoring.monitoring_service import MonitoringService
from backend.app.monitoring.scheduler import MonitoringScheduler


def cycle(db):
    return MonitoringService.run_monitoring_cycle(db)


@pytest.mark.parametrize("cpu, memory, disk, expected", [
    (80, 90, 90, []),
    (80.1, 50, 50, ["CPU"]),
    (50, 90.1, 50, ["MEMORY"]),
    (50, 50, 90.1, ["DISK"]),
    (95, 95, 95, ["CPU", "MEMORY", "DISK"]),
])
def test_thresholds(cpu, memory, disk, expected):
    issues = HealthChecker.evaluate({
        "cpu_usage": cpu, "memory_usage": memory, "disk_usage": disk
    })
    assert [issue["type"] for issue in issues] == expected


def test_normal_usage_is_saved_without_an_incident(db, set_usage):
    set_usage()
    cycle(db)
    assert db.query(MonitoringMetric).count() == 1
    assert db.query(Incident).count() == 0


def test_one_ongoing_problem_is_one_incident(db, set_usage):
    set_usage(cpu=95)
    for _ in range(4):
        cycle(db)
    set_usage(cpu=99)
    cycle(db)

    incident = db.query(Incident).one()
    assert incident.incident_type == "CPU"
    assert incident.status == "OPEN"
    assert "99%" in incident.description


def test_different_problems_are_separate_incidents(db, set_usage):
    set_usage(cpu=95, memory=95)
    cycle(db)
    types = {i.incident_type for i in db.query(Incident)}
    assert types == {"CPU", "MEMORY"}


def test_resolved_after_three_normal_readings(db, set_usage):
    set_usage(cpu=95)
    cycle(db)
    set_usage(cpu=10)

    assert cycle(db)["incidents_resolved"] == 0
    assert cycle(db)["incidents_resolved"] == 0
    assert cycle(db)["incidents_resolved"] == 1

    incident = db.query(Incident).one()
    assert incident.status == "RESOLVED"
    assert incident.resolved_at is not None


def test_short_dip_does_not_resolve(db, set_usage):
    for cpu in (95, 10, 10, 95, 10, 10):
        set_usage(cpu=cpu)
        cycle(db)
    assert db.query(Incident).one().status == "OPEN"


def test_problem_that_returns_is_a_new_incident(db, set_usage):
    for cpu in (95, 10, 10, 10, 95):
        set_usage(cpu=cpu)
        cycle(db)
    statuses = [i.status for i in db.query(Incident).order_by(Incident.id)]
    assert statuses == ["RESOLVED", "OPEN"]


def test_manual_and_healing_incidents_are_left_alone(db, set_usage):
    db.add(Incident(title="Mine", severity="LOW"))
    db.add(Incident(
        title="Busy", severity="HIGH", incident_type="CPU", status="HEALING"
    ))
    db.commit()
    set_usage()
    for _ in range(4):
        cycle(db)
    assert {i.status for i in db.query(Incident)} == {"OPEN", "HEALING"}


def test_slow_cycle_does_not_block_the_api(monkeypatch):
    monkeypatch.setattr(
        MonitoringScheduler, "_run_cycle", staticmethod(lambda: time.sleep(1))
    )

    async def longest_pause():
        MonitoringScheduler.start()
        longest = 0
        for _ in range(20):
            started = time.perf_counter()
            await asyncio.sleep(0.01)
            longest = max(longest, time.perf_counter() - started)
        await MonitoringScheduler.stop()
        return longest

    assert asyncio.run(longest_pause()) < 0.5
