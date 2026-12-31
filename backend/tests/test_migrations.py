from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext

from backend.app.core.database import Base, engine
from backend.app.core.init_db import init_db

# The tables exactly as Phases 1-8 created them.
OLD_SCHEMA = """
CREATE TABLE incidents (
    id SERIAL PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    description TEXT,
    severity VARCHAR(50) NOT NULL,
    status VARCHAR(50) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now(),
    updated_at TIMESTAMPTZ DEFAULT now()
);
CREATE INDEX ix_incidents_id ON incidents (id);
CREATE TABLE monitoring_metrics (
    id SERIAL PRIMARY KEY,
    cpu_usage FLOAT NOT NULL,
    memory_usage FLOAT NOT NULL,
    disk_usage FLOAT NOT NULL,
    created_at TIMESTAMP
);
CREATE INDEX ix_monitoring_metrics_id ON monitoring_metrics (id);
CREATE TABLE anomalies (
    id SERIAL PRIMARY KEY,
    metric_type VARCHAR NOT NULL,
    metric_value FLOAT NOT NULL,
    anomaly_score FLOAT NOT NULL,
    status VARCHAR,
    created_at TIMESTAMP
);
CREATE INDEX ix_anomalies_id ON anomalies (id);
INSERT INTO incidents (title, severity, status) VALUES
    ('CPU Usage Critical', 'HIGH', 'OPEN'),
    ('MEMORY Usage Critical', 'HIGH', 'OPEN'),
    ('Printer on fire', 'LOW', 'OPEN');
INSERT INTO monitoring_metrics (cpu_usage, memory_usage, disk_usage)
    VALUES (1, 2, 3);
"""


def assert_models_match_database():
    with engine.connect() as connection:
        differences = compare_metadata(
            MigrationContext.configure(connection), Base.metadata
        )
    assert differences == []


def test_new_database(empty_database):
    init_db()
    assert_models_match_database()


def test_existing_database_keeps_its_data(empty_database, run_sql):
    run_sql(OLD_SCHEMA)

    init_db()
    init_db()  # running it again must change nothing

    assert_models_match_database()

    rows = run_sql("SELECT title, incident_type FROM incidents ORDER BY id")
    assert [tuple(row) for row in rows] == [
        ("CPU Usage Critical", "CPU"),
        ("MEMORY Usage Critical", "MEMORY"),
        ("Printer on fire", "MANUAL"),
    ]
    assert run_sql("SELECT count(*) FROM monitoring_metrics")[0][0] == 1
