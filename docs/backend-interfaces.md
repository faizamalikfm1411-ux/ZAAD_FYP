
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

## Done in S2-FM-07
- `POST /auth/register` - user registration with hashed passwords.
- `POST /auth/login` - user login with JWT authentication.
- `GET /profile` - retrieve the authenticated user's profile.
- `PUT /profile` - create or update the authenticated user's profile.
- Field-level validation errors using the shared API error response format.
- `stores.ensure_indexes()` is called during application startup.
- Unique indexes on `users.email`, `profiles.user_id`, and `dishes.id` verified in MongoDB Atlas.

## Done in S2-FM-09
- `GET /menu` - returns live dishes sorted by ID.
- `GET /dishes/{dish_id}` - returns a live dish or `404 dish_not_found`.
- `updatedAt` API alias - menu and dish responses include the latest dish update timestamp.
- Idempotent seed script at `backend/scripts/seed_dishes.py`, with dry-run validation.
- Three test dishes successfully seeded and verified in the MongoDB Atlas `zaad.dishes` collection.
- Menu and dish routes, response schemas, and seed script covered by automated tests.

## Not done yet
- Real, verified restaurant dish data, including accurate bilingual ingredients and allergen/nutrition information.
- Production storage URLs for dish thumbnails, posters, and GLB models.
- Allergen ID vocabulary validation in the seed script.
