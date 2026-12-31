import pytest
import requests

from backend.app.ai_engine import summary_writer
from backend.app.core.config import settings
from backend.app.services.incident_service import report_incident


class Answer:
    def __init__(self, body, status_code=200):
        self.body, self.status_code = body, status_code

    def json(self):
        if isinstance(self.body, Exception):
            raise self.body
        return self.body


def says(text):
    return Answer({"choices": [{"message": {"content": text}}]})


@pytest.fixture
def model(monkeypatch):
    """Returns the requests that were sent; set .answer to change it."""
    monkeypatch.setattr(settings, "AI_BASE_URL", "http://ai.example/v1/")
    monkeypatch.setattr(settings, "AI_MODEL", "tiny")

    class Model(list):
        answer = says("  A test service was down.  ")

    calls = Model()

    def post(url, headers, json, timeout):
        calls.append((url, headers, json))
        if isinstance(calls.answer, Exception):
            raise calls.answer
        return calls.answer

    monkeypatch.setattr(summary_writer.requests, "post", post)
    return calls


@pytest.fixture
def url(client, db):
    incident, _ = report_incident(db, {
        "incident_type": "SERVICE_DOWN", "title": "Service down",
        "description": "Details here", "severity": "HIGH"
    })
    return f"/api/v1/incidents/{incident.id}/summary"


def test_without_a_model(client, url):
    assert client.post(url).status_code == 409


def test_summary_uses_the_collected_facts(client, url, model, monkeypatch):
    monkeypatch.setattr(settings, "AI_API_KEY", "ai-secret")
    response = client.post(url)
    assert response.json()["text"] == "A test service was down."
    assert response.json()["model"] == "tiny"

    (address, headers, body), = model
    assert address == "http://ai.example/v1/chat/completions"
    assert headers == {"Authorization": "Bearer ai-secret"}
    facts = body["messages"][1]["content"]
    for fact in ("Service down", "Details here", "created as a test",
                 "This computer", "Incident opened"):
        assert fact in facts

    incident, = client.get("/api/v1/incidents/").json()
    assert incident["summary"]["text"] == "A test service was down."


def test_writing_again_replaces_it(client, url, model):
    client.post(url)
    model.answer = says("<think>Let me see\n...</think>Better text.")
    assert client.post(url).json()["text"] == "Better text."


@pytest.mark.parametrize("answer, message", [
    (requests.ConnectionError("x"), "Can't reach"),
    (requests.Timeout("x"), "too long"),
    (Answer({}, 401), "status 401"),
    (Answer(ValueError("no json")), "can't read"),
    (Answer({"choices": []}), "can't read"),
    (says(None), "can't read"),
    (says("   "), "empty")
])
def test_problems_are_explained(client, url, model, answer, message):
    model.answer = answer
    response = client.post(url)
    assert response.status_code == 502
    assert message in response.json()["detail"]
    assert client.get("/api/v1/incidents/").json()[0]["summary"] is None


def test_unknown_incident(client, model):
    assert client.post("/api/v1/incidents/999/summary").status_code == 404
