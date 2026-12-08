import mongomock
import pytest
from fastapi.testclient import TestClient

from app import stores
from app.config import settings
from app.main import app


@pytest.fixture
def db(monkeypatch):
    database = mongomock.MongoClient().zaad
    monkeypatch.setattr(stores, "get_db", lambda: database)
    return database


@pytest.fixture
def api(db, monkeypatch):
    monkeypatch.setattr(settings, "jwt_secret", "test-secret-for-zaad-auth-tests-32-bytes")
    with TestClient(app) as client:
        yield client