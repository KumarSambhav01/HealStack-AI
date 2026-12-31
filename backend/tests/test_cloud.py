"""Running at hosting services, with the website somewhere else."""
import pytest
from pydantic import ValidationError

from backend.app.core import database
from backend.app.core.config import Settings, settings
from backend.app.core.database import database_url

LOGIN = "/api/v1/auth/login"
OPTIONS = "/api/v1/auth/options"
SECRET = "a long secret"


@pytest.fixture
def separate(monkeypatch):
    monkeypatch.setattr(settings, "PROXY_SECRET", SECRET)


def headers(visitor="203.0.113.5", secret=SECRET):
    return {"x-healstack-secret": secret, "x-healstack-visitor": visitor}


def test_only_the_website_gets_through(anonymous, separate):
    assert anonymous.get(OPTIONS).status_code == 403
    assert anonymous.get(OPTIONS, headers=headers(secret="x")).status_code == 403
    assert anonymous.get("/docs").status_code == 403
    assert anonymous.get(OPTIONS, headers=headers()).status_code == 200
    # Services that keep the site awake need no secret.
    assert anonymous.get("/health").status_code == 200
    assert anonymous.head("/health").status_code == 200


def test_one_visitor_does_not_lock_out_the_others(
    anonymous, separate, monkeypatch
):
    monkeypatch.setattr("backend.app.api.auth.sign_in", lambda *args: None)

    def login(visitor):
        return anonymous.post(
            LOGIN,
            json={"username": "x", "password": "x"},
            headers={**headers(visitor), "x-forwarded-for": "9.9.9.9"}
        ).status_code

    assert [login("203.0.113.5") for _ in range(11)][-1] == 429
    assert login("203.0.113.6") == 401


@pytest.mark.parametrize("text", [
    "https://a.example", "https://a.example/ ", '["https://a.example"]',
])
def test_one_origin_can_be_written_simply(monkeypatch, text):
    monkeypatch.setenv("ALLOWED_ORIGINS", text)
    assert Settings().ALLOWED_ORIGINS == ["https://a.example"]


def test_several_origins(monkeypatch):
    monkeypatch.setenv("ALLOWED_ORIGINS", "https://a.example, https://b.example")
    assert len(Settings().ALLOWED_ORIGINS) == 2


def test_cloud_database_is_always_encrypted(monkeypatch):
    monkeypatch.setattr(
        settings, "DATABASE_URL", "postgres://me:p%40ss@db.example:5432/x"
    )
    url = database_url()
    assert url.drivername == "postgresql" and url.password == "p@ss"
    assert url.query["sslmode"] == "require"


def test_special_characters_in_the_password(monkeypatch):
    monkeypatch.setattr(database.settings, "POSTGRES_PASSWORD", "a@b/c:d")
    assert database_url().password == "a@b/c:d"


def test_no_database_is_explained(monkeypatch):
    monkeypatch.setenv("POSTGRES_SERVER", "")
    monkeypatch.setenv("DATABASE_URL", "")
    with pytest.raises(ValidationError, match="No database is set"):
        Settings()
