import hashlib

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.auth import (
    create_access_token,
    get_current_user_id,
    hash_password,
    validate_jwt_secret,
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
    monkeypatch.setattr(settings, "jwt_secret", "x" * 32)


def test_password_hash_verifies_with_argon2id():
    stored = hash_password("s3cret")
    assert stored.startswith("$argon2id$")
    assert verify_password("s3cret", stored)
    assert not verify_password("wrong", stored)


def test_legacy_pbkdf2_hash_still_verifies():
    salt = bytes(range(16))
    digest = hashlib.pbkdf2_hmac("sha256", b"s3cret", salt, 200_000)
    stored = salt.hex() + "$" + digest.hex()
    assert verify_password("s3cret", stored)
    assert not verify_password("wrong", stored)


@pytest.mark.parametrize("secret_value", ["", "too-short", "x" * 31])
def test_jwt_secret_rejects_missing_or_short_values(monkeypatch, secret_value):
    monkeypatch.setattr(settings, "jwt_secret", secret_value)
    with pytest.raises(RuntimeError):
        validate_jwt_secret()


def test_jwt_secret_accepts_32_bytes(monkeypatch):
    monkeypatch.setattr(settings, "jwt_secret", "x" * 32)
    validate_jwt_secret()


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
