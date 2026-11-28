from fastapi.testclient import TestClient

from app import main


def test_startup_initializes_indexes(monkeypatch):
    called = []
    monkeypatch.setattr(main, "ensure_indexes", lambda: called.append(True))

    with TestClient(main.app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert called == [True]
