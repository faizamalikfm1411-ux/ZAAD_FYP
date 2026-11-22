
# Backend interfaces for ARIA, Guardian and intake routes

Added in branch `s2-fm-foundation-stores` (foundation for S2-FM-07 / S2-FM-09).

## Stores (`backend/app/stores.py`)
- `get_dish(dish_id) -> Dish | None`
- `list_dishes() -> list[Dish]`
- `get_profile(user_id) -> Profile | None`
- `save_profile(profile) -> None`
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
- Tests can skip login: `app.dependency_overrides[get_current_user_id] = lambda: "u1"`
- Tests can use a fake database: `monkeypatch.setattr(stores, "get_db", lambda: mongomock_db)`

## Not done yet
- `POST /auth/register`, `POST /auth/login`, `GET/PUT /profile`
- `GET /menu`, `GET /dishes/{id}`, the seed script
- `updatedAt` API alias (planned for S2-FM-09)
- Indexes are defined in `stores.ensure_indexes()` but not yet called at startup.
e