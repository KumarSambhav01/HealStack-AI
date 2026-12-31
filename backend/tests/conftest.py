"""
Tests use their own database, healstack_test, on the same PostgreSQL server.
The real healstack_db is never opened.
"""
import os

TEST_DB = "healstack_test"

# Must be set before any backend module is imported.
os.environ["POSTGRES_DB"] = TEST_DB
os.environ["HEALING_API_KEY"] = "test-key"

import psycopg2
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from backend.app.core.config import settings
from backend.app.core.database import SessionLocal, engine
from backend.app.core.init_db import init_db
from backend.app.healing import containers, temp_files
from backend.app.main import app
from backend.app.monitoring.metrics_collector import MetricsCollector


def recreate_test_database():
    assert settings.POSTGRES_DB == TEST_DB

    engine.dispose()

    connection = psycopg2.connect(
        host=settings.POSTGRES_SERVER,
        port=settings.POSTGRES_PORT,
        user=settings.POSTGRES_USER,
        password=settings.POSTGRES_PASSWORD,
        dbname="postgres"
    )
    connection.autocommit = True

    with connection.cursor() as cursor:
        cursor.execute(f"DROP DATABASE IF EXISTS {TEST_DB}")
        cursor.execute(f"CREATE DATABASE {TEST_DB}")

    connection.close()


@pytest.fixture(autouse=True)
def temp_dir(tmp_path, monkeypatch):
    """Tests never touch the real temporary folder."""
    folder = tmp_path / "temp"
    monkeypatch.setattr(temp_files, "TEMP_DIR", folder)
    return folder


@pytest.fixture(autouse=True)
def fake_docker(monkeypatch):
    """Tests never talk to the real Docker."""
    from fake_docker import FakeDocker

    fake = FakeDocker()
    monkeypatch.setattr(containers.docker, "from_env", fake.connect)
    return fake


@pytest.fixture
def empty_database():
    recreate_test_database()


@pytest.fixture
def db(empty_database):
    init_db()

    session = SessionLocal()
    yield session
    session.close()


@pytest.fixture
def client(db):
    # Not used as a context manager, so the scheduler does not start.
    return TestClient(app)


@pytest.fixture
def set_usage(monkeypatch):
    """Pretend the computer has the given usage."""

    def _set(cpu=10.0, memory=50.0, disk=40.0):
        monkeypatch.setattr(
            MetricsCollector,
            "collect_metrics",
            staticmethod(lambda: {
                "cpu_usage": cpu,
                "memory_usage": memory,
                "disk_usage": disk,
                "timestamp": "2026-01-01T00:00:00"
            })
        )

    return _set


@pytest.fixture
def run_sql():
    def _run(statement):
        with engine.begin() as connection:
            result = connection.execute(text(statement))
            return result.all() if result.returns_rows else None

    return _run
