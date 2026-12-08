
# Backend interfaces for ARIA, Guardian and intake routes

Added in branch `s2-fm-foundation-stores` (foundation for S2-FM-07 / S2-FM-09).

## Stores (`backend/app/stores.py`)
- `get_dish(dish_id) -> Dish | None`
- `list_dishes() -> list[Dish]`
- `get_profile(user_id) -> Profile | None`
- `save_profile(profile) -> None`
- `add_event(user_id, event_type, dish_id, occurred_at, idempotency_key) -> bool`
- `list_events(user_id) -> list[dict]` (chronological by `occurred_at`, then `received_at`; `_id` excluded; snake_case keys `user_id`, `type`, `dish_id`, `occurred_at`, `received_at`, `idempotency_key`)
- `ensure_indexes()` also creates `events` (`user_id` + `idempotency_key` unique, `user_id` + `occurred_at`) and `taste_fingerprints` (`user_id` unique) indexes.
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
- Events and fallback logs are stored in the MongoDB `events` and `fallback_logs` collections (snake_case fields: `user_id`, `type`, `dish_id`, `occurred_at`, `received_at`, `idempotency_key`).
- `stores.list_events(user_id)` provides chronological user-scoped event read-back (using the `(user_id, occurred_at)` index) so S4-KF-22 can implement `MongoEventLog` (snake_case <-> camelCase adapter) and fingerprint rebuild without duplicating storage logic.
- Memory storage default confirmed for Render deployment: `MEMORY_STORE=mongo` (`taste_fingerprints` collection keyed on `user_id`, unique index created in `ensure_indexes()`, matching backup/restore tooling) with `MEMORY_STORE=chroma` (`CHROMA_PATH`) optional per SRS `FR-MEM-05` / `NFR-SAFE-04`.
- Automated tests: `test_same_idempotency_key_is_stored_once` fixed by running FastAPI lifespan in `TestClient` (`conftest.py`); offline backend suite passes (`75 passed`).

## Not done yet
- Real, verified restaurant dish data, including accurate bilingual ingredients and allergen/nutrition information.
- Production storage URLs for dish thumbnails, posters, and GLB models.
- Allergen ID vocabulary validation in the seed script.
