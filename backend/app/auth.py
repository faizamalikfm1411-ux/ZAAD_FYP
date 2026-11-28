import hashlib
import hmac
import time

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import settings

ALGORITHM = "HS256"
TOKEN_TTL_SECONDS = 60 * 60 * 24
_LEGACY_PBKDF2_ITERATIONS = 200_000
_PASSWORD_HASHER = PasswordHasher(time_cost=2, memory_cost=19_456, parallelism=1)

bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    """Create a self-describing Argon2id password hash."""
    return _PASSWORD_HASHER.hash(password)


def verify_password(password: str, stored: str) -> bool:
    """Verify current Argon2id hashes and legacy PBKDF2 hashes."""
    if stored.startswith("$argon2"):
        try:
            return _PASSWORD_HASHER.verify(stored, password)
        except (InvalidHashError, VerificationError, TypeError, ValueError):
            return False

    # Backward compatibility for hashes created before the Argon2id upgrade.
    try:
        salt_hex, digest_hex = stored.split("$")
        salt = bytes.fromhex(salt_hex)
        expected_digest = bytes.fromhex(digest_hex)
        if len(salt) != 16 or len(expected_digest) != 32:
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, _LEGACY_PBKDF2_ITERATIONS
        )
    except (AttributeError, TypeError, ValueError):
        return False
    return hmac.compare_digest(digest, expected_digest)


def validate_jwt_secret() -> None:
    """Fail closed unless the HS256 signing secret has at least 256 bits."""
    secret = settings.jwt_secret
    if not secret:
        raise RuntimeError("JWT_SECRET is not set")
    if len(secret.encode("utf-8")) < 32:
        raise RuntimeError("JWT_SECRET must be at least 32 bytes for HS256")


def _secret() -> str:
    validate_jwt_secret()
    return settings.jwt_secret


def create_access_token(user_id: str) -> str:
    now = int(time.time())
    payload = {"sub": user_id, "iat": now, "exp": now + TOKEN_TTL_SECONDS}
    return jwt.encode(payload, _secret(), algorithm=ALGORITHM)


def get_current_user_id(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> str:
    if credentials is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        payload = jwt.decode(credentials.credentials, _secret(), algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid token")
    return user_id
