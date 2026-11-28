import pytest
from fastapi.testclient import TestClient

from app import main


def test_startup_validates_jwt_secret_before_initializing_indexes(monkeypatch):
    called = []
    monkeypatch.setattr(main.settings, "jwt_secret", "too-short")
    monkeypatch.setattr(main, "ensure_indexes", lambda: called.append(True))

    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        with TestClient(main.app):
            pass

    assert called == []


def test_startup_initializes_indexes(monkeypatch):
    called = []
    monkeypatch.setattr(main.settings, "jwt_secret", "x" * 32)
    monkeypatch.setattr(main, "ensure_indexes", lambda: called.append(True))

    with TestClient(main.app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert called == [True]
