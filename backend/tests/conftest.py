"""
Tests use their own database, healstack_test, on the same PostgreSQL server.
The real healstack_db is never opened.
"""
import os

TEST_DB = "healstack_test"

# Must be set before any backend module is imported.
os.environ["POSTGRES_DB"] = TEST_DB
# The tests delete their database, so never one in the cloud.
os.environ["DATABASE_URL"] = ""

import psycopg2
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from backend.app.core.config import Settings, settings

# Personal settings in .env must not change the tests, or send real messages.
# So everything except the database connection goes back to its default,
# before the other modules read it.
for name, field in Settings.model_fields.items():
    if not name.startswith("POSTGRES_"):
        setattr(settings, name, field.get_default(call_default_factory=True))

from backend.app.core.database import SessionLocal, engine
from backend.app.core.init_db import init_db
from backend.app.core.security import LIMITERS, SESSION_COOKIE
from backend.app.healing import containers, temp_files
from backend.app.main import app
from backend.app.models.user import User
from backend.app.monitoring import http_probe
from backend.app.monitoring.metrics_collector import MetricsCollector
from backend.app.services import alert_service, telegram_service
from backend.app.services.auth_service import start_session


def recreate_test_database():
    assert settings.POSTGRES_DB == TEST_DB and not settings.DATABASE_URL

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


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """A test that forgets to replace a service fails instead of using it."""

    def refuse(*args, **kwargs):
        raise AssertionError("A test tried to use the network")

    monkeypatch.setattr(alert_service.requests, "post", refuse)
    monkeypatch.setattr(telegram_service, "_bot_name", None)
    monkeypatch.setattr(telegram_service, "_next_message", 0)
    monkeypatch.setattr(http_probe, "resolve", refuse)
    monkeypatch.setattr(http_probe, "internet_works", lambda: True)
    monkeypatch.setattr(alert_service.smtplib, "SMTP", refuse)
    monkeypatch.setattr(alert_service.smtplib, "SMTP_SSL", refuse)
    for limiter in LIMITERS:
        limiter.clear()


def sign_in_client(client, db, username="tester", is_admin=True):
    # The password itself is tested in test_login.py. It is slow on purpose.
    user = db.query(User).filter_by(username=username).first()
    if user is None:
        user = User(
            username=username, password_hash="unused", is_admin=is_admin
        )
        db.add(user)
        db.commit()
    client.cookies.set(SESSION_COOKIE, start_session(db, user))
    return client


@pytest.fixture
def anonymous(db):
    return TestClient(app)


@pytest.fixture
def client(db):
    # Not used as a context manager, so the scheduler does not start.
    return sign_in_client(TestClient(app), db)


@pytest.fixture
def visitor(db):
    """Someone who signed up, not the owner."""
    return sign_in_client(
        TestClient(app), db, "ann@example.com", is_admin=False
    )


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
