from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_returns_200():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_health_db_reports_ok(monkeypatch):
    monkeypatch.setattr("app.main.ping_db", lambda: True)
    r = client.get("/health/db")
    assert r.status_code == 200
    assert r.json() == {"db": "ok"}


def test_health_db_reports_unavailable(monkeypatch):
    monkeypatch.setattr("app.main.ping_db", lambda: False)
    r = client.get("/health/db")
    assert r.status_code == 200
    assert r.json() == {"db": "unavailable"}