import json, pytest
from fastapi.testclient import TestClient
import app.main as m
from app.memory import MemoryDown
from app.agent import redact

class Fake:  # test double only
    def __init__(s): s.d = {}
    def retain(s, t, i, text, svc): s.d.setdefault(t, {})[i] = text
    def recall(s, t, q): return [{"id": i, "text": x} for i, x in s.d.get(t, {}).items()]
OUT = json.dumps({"hypotheses": [{"cause": "c", "confidence": .5, "evidence": []}], "steps": [], "verification": [], "cited_incidents": ["MADE-UP"]})
INC = {"title": "DB timeouts", "service": "orders-api", "description": "pool"}
RES = {"root_cause": "leaked sessions", "fix": "closed sessions", "evidence": "pool stable for a day", "failed_attempts": "restart", "approved_by": "sai"}
A, B = {"x-api-key": "a"}, {"x-api-key": "b"}

@pytest.fixture
def c(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "t.db")); monkeypatch.setenv("TEAM_KEYS", "a:alpha,b:beta")
    monkeypatch.setattr(m, "memory", Fake()); monkeypatch.setattr(m, "complete", lambda s, u: OUT)
    return TestClient(m.app)

def test_learn_recall_and_isolation(c):
    i = c.post("/incidents", json=INC, headers=A).json()["id"]
    assert c.post(f"/incidents/{i}/resolve", json=RES, headers=A).json()["status"] == "resolved"
    j = c.post("/incidents", json=INC, headers=A).json()["id"]
    d = c.post(f"/incidents/{j}/investigate", headers=A).json()
    assert "restart" in d["memories"][0]["text"] and d["diagnosis"]["cited_incidents"] == []
    assert c.get("/memory?q=x", headers=B).json() == []
    assert c.post(f"/incidents/{i}/investigate", headers=B).status_code == 404

def test_failures(c, monkeypatch):
    assert c.get("/incidents", headers={"x-api-key": "z"}).status_code == 401
    i = c.post("/incidents", json=INC, headers=A).json()["id"]
    assert c.post(f"/incidents/{i}/resolve", json={**RES, "evidence": ""}, headers=A).status_code == 422
    monkeypatch.setattr(m, "complete", lambda s, u: "junk")
    assert c.post(f"/incidents/{i}/investigate", headers=A).status_code == 502
    def down(*a): raise MemoryDown("down")
    monkeypatch.setattr(m.memory, "retain", down)
    assert c.post(f"/incidents/{i}/resolve", json=RES, headers=A).status_code == 503
    assert c.get("/incidents", headers=A).json()[0]["status"] == "open"

def test_redaction():
    assert "hunter2" not in redact("password=hunter2 postgres://u:hunter2@db")
