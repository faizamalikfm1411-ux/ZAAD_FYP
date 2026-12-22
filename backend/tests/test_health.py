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


def test_single_cors_middleware_no_wildcard_and_single_health_db_route():
    from fastapi.middleware.cors import CORSMiddleware

    cors_layers = [m for m in app.user_middleware if m.cls is CORSMiddleware]
    assert len(cors_layers) == 1
    assert "*" not in cors_layers[0].kwargs.get("allow_origins", [])
    health_db_routes = [r for r in app.routes if getattr(r, "path", None) == "/health/db"]
    assert len(health_db_routes) == 1