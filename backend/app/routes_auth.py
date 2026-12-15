import secrets
import uuid
from datetime import datetime, timezone

import httpx
from fastapi import APIRouter
from pymongo.errors import DuplicateKeyError

from app import stores
from app.api_schemas import AuthRequest, AuthResponse, GoogleAuthRequest, GoogleAuthResponse
from app.auth import create_access_token, hash_password, verify_password
from app.config import settings
from app.errors import ApiError
from app.schemas import User

router = APIRouter(tags=["Auth"])

# Used so an unknown email takes about as long to reject as a wrong password.
_DUMMY_HASH = hash_password("not-a-real-password")


def verify_google_id_token(credential: str, expected_client_id: str) -> dict:
    """Verify a Google Identity Services ID token via Google's tokeninfo endpoint."""
    try:
        resp = httpx.get(
            "https://oauth2.googleapis.com/tokeninfo",
            params={"id_token": credential},
            timeout=5.0,
        )
    except httpx.HTTPError as exc:
        raise ApiError(503, "google_auth_unavailable", "Could not reach Google authentication service") from exc

    if resp.status_code != 200:
        raise ApiError(401, "invalid_google_token", "Google sign-in token is invalid or expired")

    info = resp.json()
    email = str(info.get("email") or "").strip().lower()
    verified = str(info.get("email_verified") or "").lower() == "true"
    aud = str(info.get("aud") or "").strip()
    if not email or not verified:
        raise ApiError(401, "invalid_google_token", "Google account email is not verified")
    if expected_client_id and aud != expected_client_id:
        raise ApiError(401, "invalid_google_token", "Google token audience does not match this app")
    return {
        "email": email,
        "name": str(info.get("name") or email.split("@")[0]).strip(),
    }


@router.post("/auth/register", response_model=AuthResponse, status_code=201)
def register(body: AuthRequest):
    user = User(
        id=uuid.uuid4().hex,
        email=body.email.lower(),
        password_hash=hash_password(body.password),
        created_at=datetime.now(timezone.utc),
    )
    try:
        stores.create_user(user)
    except (stores.DuplicateEmailError, DuplicateKeyError):
        raise ApiError(409, "email_taken", "An account with this email already exists")
    return AuthResponse(token=create_access_token(user.id), profileComplete=False)


@router.post("/auth/login", response_model=AuthResponse)
def login(body: AuthRequest):
    user = stores.get_user_by_email(body.email.lower())
    stored_hash = user.password_hash if user else _DUMMY_HASH
    password_ok = verify_password(body.password, stored_hash)
    if user is None or not password_ok:
        raise ApiError(401, "invalid_credentials", "Invalid email or password")
    profile = stores.get_profile(user.id)
    complete = bool(profile and profile.profile_complete)
    return AuthResponse(token=create_access_token(user.id), profileComplete=complete)


@router.post("/auth/google", response_model=GoogleAuthResponse)
def google_login(body: GoogleAuthRequest):
    client_id = settings.google_client_id.strip()
    if not client_id:
        raise ApiError(503, "google_auth_not_configured", "Google sign-in is not configured on this server")
    info = verify_google_id_token(body.credential, client_id)
    email = info["email"]
    user = stores.get_user_by_email(email)
    if user is None:
        user = User(
            id=uuid.uuid4().hex,
            email=email,
            password_hash=hash_password(secrets.token_urlsafe(32)),
            created_at=datetime.now(timezone.utc),
        )
        try:
            stores.create_user(user)
        except (stores.DuplicateEmailError, DuplicateKeyError):
            user = stores.get_user_by_email(email)
            if user is None:
                raise ApiError(500, "auth_error", "Could not create Google account")
    profile = stores.get_profile(user.id)
    complete = bool(profile and profile.profile_complete)
    return GoogleAuthResponse(
        token=create_access_token(user.id),
        profileComplete=complete,
        email=email,
        name=info["name"],
    )
