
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
## Done in S4-FM-22
- `POST /events` - records an authenticated user's dish event (`viewed`, `selected`, `rejected`, or `consumed`).
- Optional `Idempotency-Key` header - prevents the same user from storing an event twice with the same key.
- Duplicate event requests return `202` with `{"stored": false}`; newly stored events return `202` with `{"stored": true}`.
- Dish IDs are stored as received and are not validated against the menu.
- `POST /logs/fallback` - records authenticated fallback results with a reason (`timeout`, `error`, or `offline`), endpoint, and occurrence timestamp; returns `204`.
- Events and fallback logs are stored in the MongoDB `events` and `fallback_logs` collections.
- Events are not read back by any endpoint yet; future memory functionality will consume them.
- Automated tests: 71 passed, 1 failed. The remaining failure is `test_same_idempotency_key_is_stored_once`; real MongoDB testing successfully verified duplicate prevention.

## Not done yet
- Real, verified restaurant dish data, including accurate bilingual ingredients and allergen/nutrition information.
- Production storage URLs for dish thumbnails, posters, and GLB models.
- Allergen ID vocabulary validation in the seed script.
