import uuid
from datetime import datetime, timezone

from fastapi import APIRouter
from pymongo.errors import DuplicateKeyError

from app import stores
from app.api_schemas import AuthRequest, AuthResponse
from app.auth import create_access_token, hash_password, verify_password
from app.errors import ApiError
from app.schemas import User

router = APIRouter(tags=["Auth"])

# Used so an unknown email takes about as long to reject as a wrong password.
_DUMMY_HASH = hash_password("not-a-real-password")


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
