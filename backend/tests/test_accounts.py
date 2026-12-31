import re
from datetime import datetime, timedelta, timezone

import pytest

from backend.app.core.config import settings
from backend.app.models.endpoint import Endpoint
from backend.app.models.user import EmailToken, User, UserSession
from backend.app.services import alert_service, telegram_service
from backend.app.services.auth_service import save_user, sign_in

AUTH = "/api/v1/auth"
ACCOUNT = "/api/v1/account/"
EMAIL = "ben@example.com"
PASSWORD = "correct horse battery"


@pytest.fixture
def letters(monkeypatch):
    monkeypatch.setattr(settings, "SIGN_UP_OPEN", True)
    monkeypatch.setattr(settings, "SMTP_HOST", "mail.example")
    sent = []
    monkeypatch.setattr(
        "backend.app.api.auth.deliver",
        lambda channel, subject, body, recipient: sent.append(
            (recipient, subject, body)
        )
    )
    return sent


def link_token(letter, page):
    return re.search(rf"/{page}#(\S+)", letter[2]).group(1)


def sign_up(client, email=EMAIL, password=PASSWORD):
    return client.post(
        f"{AUTH}/sign-up", json={"email": email, "password": password}
    )


def login(client, password=PASSWORD, email=EMAIL):
    return client.post(
        f"{AUTH}/login", json={"username": email, "password": password}
    ).status_code


def test_sign_up_is_closed_by_default(anonymous, db):
    assert anonymous.get(f"{AUTH}/options").json()["sign_up_open"] is False
    assert sign_up(anonymous).status_code == 403
    assert db.query(EmailToken).count() == 0


def test_public_site_without_mail_server_stays_closed(anonymous, monkeypatch):
    monkeypatch.setattr(settings, "SIGN_UP_OPEN", True)
    assert anonymous.get(f"{AUTH}/options").json()["sign_up_open"] is True
    monkeypatch.setattr(settings, "COOKIE_SECURE", True)
    assert sign_up(anonymous).status_code == 403


def test_sign_up_needs_the_email(anonymous, db, letters):
    assert sign_up(anonymous, " Ben@Example.com ").status_code == 202
    assert login(anonymous) == 401
    assert db.query(User).count() == 0

    (letter,) = letters
    assert letter[0] == EMAIL
    token = link_token(letter, "confirm")
    confirm = {"json": {"token": token}}
    assert anonymous.post(f"{AUTH}/confirm", **confirm).json() == {
        "email": EMAIL
    }
    assert login(anonymous) == 204
    assert anonymous.get(f"{AUTH}/me").json() == {
        "username": EMAIL, "is_admin": False, "monitors_server": True
    }
    # The link works once
    assert anonymous.post(f"{AUTH}/confirm", **confirm).status_code == 410


def test_existing_accounts_are_not_revealed(anonymous, db, letters):
    save_user(db, EMAIL, PASSWORD)
    known = sign_up(anonymous, password="attackers password")
    unknown = sign_up(anonymous, "new@example.com")
    assert (known.status_code, known.text) == (
        unknown.status_code, unknown.text
    )
    assert "already have an account" in letters[0][1]
    # The password from the form is not used
    assert login(anonymous) == 204


def test_each_link_belongs_to_its_own_password(anonymous, letters):
    sign_up(anonymous)
    sign_up(anonymous, password="attackers password")
    token = link_token(letters[0], "confirm")
    anonymous.post(f"{AUTH}/confirm", json={"token": token})
    assert login(anonymous, "attackers password") == 401
    assert login(anonymous) == 204


def test_inboxes_are_not_flooded(anonymous, letters):
    codes = [sign_up(anonymous).status_code for _ in range(5)]
    assert codes == [202] * 5
    assert len(letters) == 3


def test_forms_are_limited_per_address(anonymous, letters):
    codes = [
        sign_up(anonymous, f"user{i}@example.com").status_code
        for i in range(12)
    ]
    assert codes == [202] * 10 + [429] * 2


@pytest.mark.parametrize("email, password", [
    ("not an email", PASSWORD),
    ("ben@example.com\nBcc: all@example.com", PASSWORD),
    ("ben@localhost", PASSWORD),
    ("a@example.com,b@example.com", PASSWORD),
    (EMAIL, "short")
])
def test_bad_details_are_refused(anonymous, letters, email, password):
    assert sign_up(anonymous, email, password).status_code == 422
    assert letters == []


def test_forgotten_password(anonymous, db, letters):
    save_user(db, EMAIL, PASSWORD)
    old_session = sign_in(db, EMAIL, PASSWORD)

    def forgot(email):
        return anonymous.post(f"{AUTH}/forgot", json={"email": email})

    assert forgot("nobody@example.com").status_code == 202
    assert letters == []
    assert forgot(EMAIL).status_code == 202
    forgot(EMAIL)
    tokens = [link_token(letter, "reset") for letter in letters]

    def reset(token, password="a brand new password"):
        return anonymous.post(
            f"{AUTH}/reset", json={"token": token, "password": password}
        ).status_code

    assert reset(tokens[0], "short") == 422
    assert reset(tokens[0]) == 204
    # The other link and all sessions are gone as well
    assert reset(tokens[1]) == 410
    assert old_session and db.query(UserSession).count() == 0
    assert login(anonymous) == 401
    assert login(anonymous, "a brand new password") == 204


def test_links_expire_and_have_one_purpose(anonymous, db, letters):
    sign_up(anonymous)
    token = link_token(letters[0], "confirm")
    assert anonymous.post(f"{AUTH}/reset", json={
        "token": token, "password": PASSWORD
    }).status_code == 410
    assert db.query(EmailToken).one().token_hash != token
    db.query(EmailToken).update({
        "expires_at": datetime.now(timezone.utc) - timedelta(seconds=1)
    })
    db.commit()
    assert anonymous.post(
        f"{AUTH}/confirm", json={"token": token}
    ).status_code == 410


def test_change_password(anonymous, db):
    save_user(db, EMAIL, PASSWORD)
    other_browser = sign_in(db, EMAIL, PASSWORD)
    login(anonymous)

    def change(current, new="a brand new password"):
        return anonymous.put(
            f"{ACCOUNT}password", json={"current": current, "new": new}
        ).status_code

    assert change("wrong") == 403
    assert change(PASSWORD, "short") == 422
    assert change(PASSWORD) == 204
    assert anonymous.get(ACCOUNT).status_code == 200
    anonymous.cookies.clear()
    anonymous.cookies.set("healstack_session", other_browser)
    assert anonymous.get(ACCOUNT).status_code == 401


def test_delete_account_with_everything(anonymous, db):
    save_user(db, EMAIL, PASSWORD)
    user = db.query(User).one()
    db.add(Endpoint(user_id=user.id, name="x", url="https://x.example/"))
    db.commit()
    login(anonymous)

    def delete(password):
        return anonymous.post(
            f"{ACCOUNT}delete", json={"password": password}
        ).status_code

    # Accounts made with the script belong to owners.
    assert delete(PASSWORD) == 409
    user.is_admin = False
    db.commit()
    assert delete("wrong") == 403
    assert delete(PASSWORD) == 204
    assert db.query(User).count() == db.query(Endpoint).count() == 0


def test_blocking_a_user(client, visitor, db):
    users = client.get("/api/v1/users/").json()
    ids = {user["username"]: user["id"] for user in users}

    def block(name, is_blocked=True):
        return client.put(
            f"/api/v1/users/{ids[name]}", json={"is_blocked": is_blocked}
        ).status_code

    assert block("tester") == 409
    assert visitor.get(ACCOUNT).status_code == 200
    assert block("ann@example.com") == 204
    assert visitor.get(ACCOUNT).status_code == 401


# Telegram


@pytest.fixture
def bot(monkeypatch):
    monkeypatch.setattr(settings, "TELEGRAM_BOT_TOKEN", "123:secret")
    updates, sent = [], []

    class Answer:
        status_code = 200

        def __init__(self, result):
            self.result = result

        def json(self):
            return {"result": self.result}

    def post(url, json, timeout):
        method = url.rsplit("/", 1)[1]
        if method == "getMe":
            return Answer({"username": "healstack_bot"})
        if method == "getUpdates":
            return Answer([
                u for u in updates if u["update_id"] >= json["offset"]
            ])
        sent.append((json["chat_id"], json["text"]))
        return Answer({})

    # Both modules share the same requests module
    monkeypatch.setattr(alert_service.requests, "post", post)

    def write(text, chat_id=77, chat_type="private"):
        updates.append({
            "update_id": 500 + len(updates),
            "message": {
                "text": text, "chat": {"id": chat_id, "type": chat_type}
            }
        })

    write.sent = sent
    return write


def test_connect_telegram(visitor, client, db, bot):
    url = visitor.post(f"{ACCOUNT}telegram").json()["url"]
    assert url.startswith("https://t.me/healstack_bot?start=")
    code = url.split("=")[1]

    finish = f"{ACCOUNT}telegram/finish"
    assert visitor.post(finish).status_code == 409
    bot("/start wrong-code", chat_id=1)
    bot("hello", chat_id=2)
    bot(f"/start {code}", chat_id=3, chat_type="group")
    bot(f"/start {code}")
    # Someone else asking reads the messages, and nothing gets lost.
    client.post(f"{ACCOUNT}telegram")
    assert client.post(finish).status_code == 409
    assert visitor.post(finish).json()["channels"] == {"TELEGRAM": "77"}
    assert bot.sent[0][0] == "77"

    # The code works only once
    bot(f"/start {code}", chat_id=666)
    client.post(finish)
    db.expire_all()
    ann = db.query(User).filter_by(username="ann@example.com").one()
    assert ann.telegram_chat_id == "77"

    assert visitor.delete(f"{ACCOUNT}telegram").status_code == 204
    assert visitor.get(ACCOUNT).json()["channels"] == {}


def test_telegram_errors_hide_the_token(visitor, monkeypatch, capsys):
    monkeypatch.setattr(settings, "TELEGRAM_BOT_TOKEN", "123:secret")

    def broken(url, json, timeout):
        raise telegram_service.requests.ConnectionError(url)

    monkeypatch.setattr(telegram_service.requests, "post", broken)
    response = visitor.post(f"{ACCOUNT}telegram")
    assert response.status_code == 502
    assert "secret" not in response.text + capsys.readouterr().out


def test_email_alerts_can_be_turned_off(visitor, monkeypatch):
    monkeypatch.setattr(settings, "SMTP_HOST", "mail.example")
    assert visitor.get(ACCOUNT).json()["channels"] == {
        "EMAIL": "ann@example.com"
    }
    answer = visitor.put(ACCOUNT, json={"email_alerts": False}).json()
    assert answer["channels"] == {}
    assert visitor.post(f"{ACCOUNT}test").status_code == 409
