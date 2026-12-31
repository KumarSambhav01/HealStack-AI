import random

import pytest

from backend.app.models.monitoring_metric import MonitoringMetric

INCIDENTS = "/api/v1/incidents/"


def create(client):
    response = client.post(INCIDENTS, json={"title": "Test", "severity": "LOW"})
    assert response.status_code == 200
    return response.json()


def test_incident_lifecycle(client):
    incident = create(client)
    url = f"{INCIDENTS}{incident['id']}"
    assert incident["status"] == "OPEN"
    assert incident["incident_type"] == "MANUAL"

    resolved = client.put(url, json={"status": "RESOLVED"}).json()
    assert resolved["resolved_at"] is not None

    reopened = client.put(url, json={"status": "OPEN"}).json()
    assert reopened["resolved_at"] is None

    assert client.delete(url).status_code == 200
    assert client.get(url).status_code == 404


@pytest.mark.parametrize("body", [
    {"status": "BANANA"},
    {"status": None},
    {"title": None},
    {"title": ""},
])
def test_bad_updates_are_rejected(client, body):
    incident = create(client)
    url = f"{INCIDENTS}{incident['id']}"
    assert client.put(url, json=body).status_code == 422
    assert client.get(url).json() == incident


def test_history_limit_returns_newest_first(client, db):
    for cpu in range(5):
        db.add(MonitoringMetric(cpu_usage=cpu, memory_usage=1, disk_usage=1))
        db.commit()

    url = "/api/v1/monitoring/history"
    assert len(client.get(url).json()) == 5
    rows = client.get(url, params={"limit": 2}).json()
    assert [row["cpu_usage"] for row in rows] == [4, 3]
    assert client.get(url, params={"limit": 0}).status_code == 422


def test_dashboard(client):
    data = client.get("/api/v1/monitoring/dashboard").json()
    assert data["latest_metric"] is None
    assert data["thresholds"] == {
        "cpu_usage": 80, "memory_usage": 90, "disk_usage": 90
    }


def test_anomaly_detection_still_works(client, db):
    random.seed(1)
    for _ in range(40):
        db.add(MonitoringMetric(
            cpu_usage=random.gauss(30, 3),
            memory_usage=random.gauss(60, 1),
            disk_usage=40
        ))
    db.add(MonitoringMetric(cpu_usage=99, memory_usage=95, disk_usage=40))
    db.commit()

    found = client.post("/api/v1/anomalies/run").json()
    assert 99 in [anomaly["metric_value"] for anomaly in found]
    assert len(client.get("/api/v1/anomalies/").json()) == len(found)


@pytest.mark.parametrize("origin, allowed", [
    ("http://localhost:3000", True),
    ("https://evil.example", False),
])
def test_only_the_frontend_may_call_from_a_browser(client, origin, allowed):
    headers = client.get("/health", headers={"Origin": origin}).headers
    assert ("access-control-allow-origin" in headers) is allowed
