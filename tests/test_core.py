"""Smoke tests for core flows."""
import os
import tempfile
from pathlib import Path

import pytest

BASE = Path(__file__).resolve().parents[1]
os.environ["WB_AI_DATA"] = str(Path(tempfile.mkdtemp()) / "data")

import sys
sys.path.insert(0, str(BASE))


@pytest.fixture()
def client():
    from wb_ai.config import ensure_dirs
    ensure_dirs()
    from wb_ai.db import ensure_db
    ensure_db()
    from fastapi.testclient import TestClient
    from wb_ai.api.server import app
    with TestClient(app) as c:
        yield c


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_models_crud(client):
    assert client.get("/api/models").status_code == 200
    r = client.post("/api/models", json={
        "id": "test-model", "name": "Test Model", "family": "test",
        "size_bytes": 1024, "context_window": 2048,
    })
    assert r.status_code == 200
    models = client.get("/api/models").json()
    assert any(m["id"] == "test-model" for m in models)
    assert client.delete("/api/models/test-model").status_code == 200


def test_chat_stub(client):
    client.post("/api/models", json={"id": "stub-model", "name": "Stub"})
    r = client.post("/api/chat", json={
        "conversation_id": "c1", "model": "stub-model", "message": "hello",
    })
    assert r.status_code == 200
    data = r.json()
    assert data["message"]["role"] == "assistant"
    assert "offline stub" in data["message"]["content"]
    msgs = client.get("/api/conversations/c1").json()["messages"]
    assert len(msgs) == 2


def test_skills_and_plugins(client):
    assert client.get("/api/skills").status_code == 200
    r = client.post("/api/skills", json={"name": "be nice", "content": "Be warm and clear."})
    assert r.status_code == 200
    sid = r.json()["skill"]["id"]
    assert client.get("/api/skills").json()
    assert client.delete(f"/api/skills/{sid}").status_code == 200
    assert client.get("/api/plugins").status_code == 200


def test_library_roundtrip(client, tmp_path):
    img = tmp_path / "a.png"
    img.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 100)
    r = client.post("/api/library", json={"path": str(img)})
    assert r.status_code == 200
    item = r.json()["item"]
    assert item["kind"] == "image"
    assert client.get("/api/library").json()
    assert client.delete(f"/api/library/{item['id']}").status_code == 200


def test_ui_served(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "WB AI" in r.text
