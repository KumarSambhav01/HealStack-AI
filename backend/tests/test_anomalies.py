import random

from backend.app.models.anomaly import Anomaly
from backend.app.models.monitoring_metric import MonitoringMetric
from backend.app.services.anomaly_detection_service import (
    run_anomaly_detection
)

RUN = "/api/v1/anomalies/run"


def add(db, count, cpu=10, memory=60, spread=2):
    for _ in range(count):
        db.add(MonitoringMetric(
            cpu_usage=max(random.gauss(cpu, spread), 0),
            memory_usage=random.gauss(memory, 1),
            disk_usage=40
        ))
        db.flush()
    db.commit()


def test_needs_enough_history(client, db):
    add(db, 30)
    assert client.post(RUN).json() == []


def test_unusual_reading_is_found_once_with_a_real_score(client, db):
    random.seed(1)
    add(db, 60)
    assert client.post(RUN).json() == []

    add(db, 1, cpu=95)
    found = client.post(RUN).json()
    assert len(found) == 1
    assert found[0]["metric_type"] == "cpu_usage"
    assert found[0]["metric_value"] > 85
    assert 8 < found[0]["typical_value"] < 12
    assert 0.5 < found[0]["anomaly_score"] < 1

    assert client.post(RUN).json() == []
    assert len(client.get("/api/v1/anomalies/").json()) == 1


def test_scores_differ(client, db):
    random.seed(1)
    add(db, 80)
    client.post(RUN)
    add(db, 1, cpu=95)
    add(db, 1, cpu=95, memory=95)
    scores = {a["anomaly_score"] for a in client.post(RUN).json()}
    assert len(scores) == 2


def test_the_right_metric_is_named(client, db):
    random.seed(1)
    add(db, 60)
    client.post(RUN)
    add(db, 1, memory=93)
    assert client.post(RUN).json()[0]["metric_type"] == "memory_usage"


def test_values_never_seen_before_are_unusual(client, db):
    random.seed(1)
    add(db, 400, cpu=20, memory=80, spread=8)
    client.post(RUN)
    add(db, 1, cpu=20, memory=97, spread=0)
    assert client.post(RUN).json()[0]["metric_type"] == "memory_usage"


def test_small_changes_on_a_quiet_computer_are_ignored(client, db):
    random.seed(1)
    add(db, 100, cpu=2, spread=0.2)
    client.post(RUN)
    add(db, 5, cpu=9, spread=0.2)
    assert client.post(RUN).json() == []


def test_unusually_low_usage_is_not_reported(client, db):
    random.seed(1)
    add(db, 100, cpu=60, memory=80)
    client.post(RUN)
    add(db, 1, cpu=1, memory=20)
    assert client.post(RUN).json() == []


def test_normal_days_give_few_false_alarms(db):
    random.seed(7)
    for _ in range(10):
        add(db, 60, cpu=12, spread=5)
        run_anomaly_detection(db)
    assert db.query(Anomaly).count() <= 600 * 0.01


def test_old_made_up_anomalies_are_hidden(client, db):
    db.add(Anomaly(
        metric_type="system_metrics", metric_value=1, anomaly_score=1
    ))
    db.commit()
    assert client.get("/api/v1/anomalies/").json() == []
    assert client.get("/api/v1/anomalies/latest").json() is None
