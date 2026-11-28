import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.auth import (
    create_access_token,
    get_current_user_id,
    hash_password,
    verify_password,
)
from app.config import settings

app = FastAPI()


@app.get("/me")
def me(user_id: str = Depends(get_current_user_id)):
    return {"user_id": user_id}


client = TestClient(app)


@pytest.fixture(autouse=True)
def secret(monkeypatch):
    monkeypatch.setattr(settings, "jwt_secret", "test-secret-for-zaad-auth-tests-32-bytes")


def test_password_hash_verifies():
    stored = hash_password("s3cret")
    assert verify_password("s3cret", stored)
    assert not verify_password("wrong", stored)


def test_valid_token_returns_user_id():
    token = create_access_token("u42")
    r = client.get("/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert r.json() == {"user_id": "u42"}


def test_missing_token_is_401():
    assert client.get("/me").status_code == 401


def test_garbage_token_is_401():
    r = client.get("/me", headers={"Authorization": "Bearer not-a-token"})
    assert r.status_code == 401