# Backend interfaces for ARIA, Guardian and intake routes

Foundation for S2-FM-07 / S2-FM-09.

## Stores (`backend/app/stores.py`)
- `get_dish(dish_id) -> Dish | None`
- `list_dishes() -> list[Dish]`
- `upsert_dish(dish) -> None`
- `get_profile(user_id) -> Profile | None`
- `save_profile(profile) -> None`
- `get_user_by_email(email) -> User | None`
- `create_user(user) -> None`
- `ensure_indexes() -> None`
- Models are in `backend/app/schemas.py`.

## Current user (`backend/app/auth.py`)
```python
from fastapi import Depends
from app.auth import get_current_user_id

@router.post("/allergy/check")
def check(body: Body, user_id: str = Depends(get_current_user_id)):
    profile = get_profile(user_id)
```
- Reads `Authorization: Bearer <token>` and returns the user id (the token's `sub`).
- A missing, bad or expired token gives `401`.
- Passwords are stored as salted PBKDF2-HMAC-SHA256 hashes.
- Access tokens use HS256 and require `JWT_SECRET` to be configured.
- Tests can override the dependency: `app.dependency_overrides[get_current_user_id] = lambda: "u1"`.
- Tests can use a fake database: `monkeypatch.setattr(stores, "get_db", lambda: mongomock_db)`.

## Not done yet
- `POST /auth/register`, `POST /auth/login`, `GET/PUT /profile`
- `GET /menu`, `GET /dishes/{id}`, the seed script
- `updatedAt` API alias (planned for S2-FM-09)

## Database index lifecycle
- `ensure_indexes()` creates unique indexes for user email, profile user id and dish id.
- FastAPI calls `ensure_indexes()` during application startup.
- Startup fails if MongoDB index initialization fails, rather than serving requests without the uniqueness guarantees.
