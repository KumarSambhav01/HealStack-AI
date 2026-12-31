import re
from datetime import datetime, timedelta, timezone

import pytest

from backend.app.core.config import settings
from backend.app.main import app
from backend.app.models.user import User, UserSession
from backend.app.services.auth_service import (
    get_session_user,
    save_user,
    sign_in
)

LOGIN = "/api/v1/auth/login"
ME = "/api/v1/auth/me"
PASSWORD = "correct horse battery"


@pytest.fixture
def account(db):
    save_user(db, "Kumar", PASSWORD)


def login(client, username="kumar", password=PASSWORD, **options):
    return client.post(
        LOGIN, json={"username": username, "password": password}, **options
    )


def test_sign_in_and_out(anonymous, account):
    assert anonymous.get(ME).status_code == 401

    response = login(anonymous, " KUMAR ")
    assert response.status_code == 204
    cookie = response.headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie
    assert "Secure" not in cookie
    assert anonymous.get(ME).json() == {
        "username": "kumar", "is_admin": True, "monitors_server": True
    }

    token = anonymous.cookies["healstack_session"]
    assert anonymous.post("/api/v1/auth/logout").status_code == 204
    # The old cookie is worthless, even if someone kept a copy.
    anonymous.cookies.set("healstack_session", token)
    assert anonymous.get(ME).status_code == 401


@pytest.mark.parametrize("username, password", [
    ("kumar", "wrong password"), ("nobody", PASSWORD)
])
def test_wrong_details_get_the_same_answer(
    anonymous, account, username, password
):
    response = login(anonymous, username, password)
    assert response.status_code == 401
    assert response.json()["detail"] == "The user name or password is wrong"


def test_guessing_is_slowed_down(anonymous, account, monkeypatch):
    monkeypatch.setattr(
        "backend.app.api.auth.sign_in", lambda *args: None
    )
    codes = [login(anonymous, password="x").status_code for _ in range(12)]
    assert codes == [401] * 10 + [429] * 2


# Every address the app has, so that a new one can't be forgotten here.
PUBLIC = {
    "/", "/health", LOGIN, "/api/v1/auth/logout", "/api/v1/auth/options",
    "/api/v1/auth/sign-up", "/api/v1/auth/confirm", "/api/v1/auth/forgot",
    "/api/v1/auth/reset"
}
ROUTES = [
    (method.upper(), path)
    for path, methods in app.openapi()["paths"].items()
    for method in methods
    if path not in PUBLIC
]


# What people who signed up may use. Everything else is for owners.
FOR_EVERYONE = ("/api/v1/endpoints/", "/api/v1/account/", ME)


def call(client, method, path):
    url = re.sub(r"{\w+_id}", "1", path).replace("{name}", "service")
    body = {
        "/api/v1/agent/readings": {
            "cpu_usage": 1, "memory_usage": 1, "disk_usage": 1
        }
    }.get(path, {})
    return client.request(method, url, json=body)


@pytest.mark.parametrize("method, path", ROUTES)
def test_nothing_works_without_signing_in(anonymous, method, path):
    response = call(anonymous, method, path)
    assert response.status_code == 401, (method, path, response.text)


@pytest.mark.parametrize("method, path", [
    route for route in ROUTES
    if not route[1].startswith((*FOR_EVERYONE, "/api/v1/agent/"))
])
def test_visitors_cannot_reach_the_owners_computer(visitor, method, path):
    response = call(visitor, method, path)
    assert response.status_code == 403, (method, path, response.text)


def test_there_are_many_protected_routes():
    assert len(ROUTES) > 20


def test_other_websites_are_refused(client):
    url = "/api/v1/incidents/"
    body = {"title": "x", "severity": "LOW"}
    evil = {"Origin": "https://evil.example"}
    own = {"Origin": "http://localhost:3000"}
    assert client.post(url, json=body, headers=evil).status_code == 403
    assert client.post(url, json=body, headers=own).status_code == 200


def test_login_from_other_websites_is_refused(anonymous, account):
    response = login(anonymous, headers={"Origin": "https://evil.example"})
    assert response.status_code == 403


def test_cookie_is_secure_over_https(anonymous, account, monkeypatch):
    monkeypatch.setattr(settings, "COOKIE_SECURE", True)
    assert "Secure" in login(anonymous).headers["set-cookie"]


def test_session_expires(db, account):
    token = sign_in(db, "kumar", PASSWORD)
    assert get_session_user(db, token).username == "kumar"
    db.query(UserSession).update(
        {"expires_at": datetime.now(timezone.utc) - timedelta(seconds=1)}
    )
    db.commit()
    assert get_session_user(db, token) is None


def test_new_password_signs_out_everywhere(db, account):
    token = sign_in(db, "kumar", PASSWORD)
    assert save_user(db, "KUMAR", "another long password") is False
    assert db.query(User).count() == 1
    assert get_session_user(db, token) is None
    assert sign_in(db, "kumar", PASSWORD) is None
    assert sign_in(db, "kumar", "another long password")


def test_secrets_are_not_stored_readable(db, account):
    token = sign_in(db, "kumar", PASSWORD)
    assert PASSWORD not in db.query(User).one().password_hash
    assert db.query(UserSession).one().token_hash != token


@pytest.mark.parametrize("username, password", [
    ("kumar", "short"), ("  ", PASSWORD), ("x" * 255, PASSWORD)
])
def test_bad_accounts_are_refused(db, username, password):
    with pytest.raises(ValueError):
        save_user(db, username, password)
    assert db.query(User).count() == 0
