"""HTTP API tests: the FastAPI server with a scripted fake model (no API keys, no network)."""

import pytest
from fastapi.testclient import TestClient
from helpers import ScriptedModel, call
from langchain_core.messages import AIMessage

from agent import config, db
from agent.graph import build_graph
from agent.tools.notes import save_note_impl
from server import create_app


@pytest.fixture(autouse=True)
def fresh_db(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATABASE_URL", f"sqlite:///{tmp_path / 'api.db'}")


def client_for(*messages, **app_kwargs):
    graph = build_graph(llm=ScriptedModel(messages=iter(messages)))
    return TestClient(create_app(graph=graph, **app_kwargs))


def test_chat_matches_the_n8n_webhook_contract():
    client = client_for(AIMessage(content="Hello from LangGraph"))
    # exactly what web/app.js sends to the n8n chat webhook today
    r = client.post("/chat", json={"action": "sendMessage", "sessionId": "vs-abc", "chatInput": "hi"})
    assert r.status_code == 200
    assert r.json() == {"output": "Hello from LangGraph"}  # web/app.js reads d.output


def test_chat_runs_tools_and_remembers_the_session():
    client = client_for(
        call("calculator", {"expression": "31 - 22"}, "1"),
        AIMessage(content="9 days left"),
        AIMessage(content="second answer"),
    )
    assert client.post("/chat", json={"sessionId": "s1", "chatInput": "days left?"}).json()["output"] == "9 days left"
    assert client.post("/chat", json={"sessionId": "s1", "chatInput": "and now?"}).json()["output"] == "second answer"


def test_chat_validation():
    client = client_for()
    assert client.post("/chat", json={"chatInput": "   "}).status_code == 422
    assert client.post("/chat", json={}).status_code == 422
    assert client.post("/chat", json={"chatInput": "x" * (config.MAX_INPUT_CHARS + 1)}).status_code == 422


def test_chat_rate_limit():
    client = client_for(AIMessage(content="a"), AIMessage(content="b"), rate_limit=2)
    assert client.post("/chat", json={"chatInput": "1"}).status_code == 200
    assert client.post("/chat", json={"chatInput": "2"}).status_code == 200
    r = client.post("/chat", json={"chatInput": "3"})
    assert r.status_code == 429 and "Too many requests" in r.json()["detail"]


def test_chat_failure_is_a_clean_502():
    class Broken:
        checkpointer = None

        def invoke(self, *a, **k):
            raise RuntimeError("secret internal detail")

    client = TestClient(create_app(graph=Broken(), rate_limit=0))
    r = client.post("/chat", json={"chatInput": "hi"})
    assert r.status_code == 502 and "secret" not in r.text


def test_cors_allows_only_the_configured_site():
    client = client_for(allowed_origins=["https://vitalscope.netlify.app"])
    headers = {"Origin": "https://vitalscope.netlify.app", "Access-Control-Request-Method": "POST",
               "Access-Control-Request-Headers": "content-type"}
    ok = client.options("/chat", headers=headers)
    assert ok.headers["access-control-allow-origin"] == "https://vitalscope.netlify.app"
    bad = client.options("/chat", headers={**headers, "Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in bad.headers


def test_notes_endpoints_and_protected_reset():
    save_note_impl("Sleep", "7-9 hours")
    client = client_for(admin_key="s3cret")

    listing = client.get("/notes").json()
    assert listing["count"] == 1 and listing["notes"][0]["title"] == "Sleep"

    assert client.post("/notes/reset").status_code == 403  # no key
    assert client.post("/notes/reset", headers={"X-Admin-Key": "wrong"}).status_code == 403
    assert client.get("/notes").json()["count"] == 1  # still there

    r = client.post("/notes/reset", headers={"X-Admin-Key": "s3cret"})
    assert r.status_code == 200 and r.json() == {"deleted": 1}
    assert client.get("/notes").json() == {"count": 0, "notes": []}


def test_reset_is_disabled_without_an_admin_key():
    client = client_for(admin_key="")
    r = client.post("/notes/reset", headers={"X-Admin-Key": ""})
    assert r.status_code == 403 and "disabled" in r.json()["detail"]


def test_health_reports_status_without_secrets(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "super-secret-value")
    body = client_for().get("/health").json()
    assert body["status"] == "ok" and body["database"] == "sqlite" and body["llm_key_set"] is True
    assert "super-secret-value" not in str(body)
