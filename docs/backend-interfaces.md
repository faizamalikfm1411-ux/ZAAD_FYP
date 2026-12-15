# Backend interfaces for ARIA, Guardian and intake routes

Added in branch `s2-fm-foundation-stores` and updated for S4-FM-22 / recorded alignment decisions (`2026-12-15`). The canonical contract targets PR #66 at `9e9b57b`; that PR is not merged into main.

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

## Canonical integration status

- Auth, Profile, Menu and dish detail routes, seed loader, API `updatedAt` aliases and startup index setup were originally pending on the foundation branch. PR #66 contains their canonical implementation; it is not merged into current main.
- Rules, Guardian and Intake routes already exist on main. PR #66 contains their canonical integration and hardening.
- The pending Guardian fix `fix/canonical-guardian-urdu` at `4447fc1` adds rules v0.6.0 (`wheat` / `گندم`, 84 shared cases) and the approved bilingual completeness policy: missing or malformed ingredient data fails closed to UNAVAILABLE, unless a confirmed match in either language yields DANGER. It is not yet part of PR #66 or main; frontend parity is pending.
- Live Atlas, staging, and browser CORS verification are separate from documentation and offline CI.

## Events and fallback logging (`POST /events`, `POST /logs/fallback`, S4-FM-22 + Agreed Decision 2)
- `POST /events` (`x-implementation-status: implemented-on-branch-pending-integration` (`events/canonical-port` at `992cb76`), owner: Faiza Malik, sprint `S4-FM-22`): the agreed contract records an authenticated user's dish event (`viewed`, `selected`, `rejected`, or `consumed`).
- Rejects timezone-naive `occurredAt` with `422` (`field: "occurredAt"`, `code: "timezone_aware"`).
- Rejects unknown or non-live `dishId` with `404` (`dish_not_found`) — *Agreed Decision 2 (2026-12-15); implemented and tested in the canonical Events port, not merged. PR #49/#55 are historical implementations pending replacement.*
- `Idempotency-Key` header prevents the same user from storing an event twice with the same key (`202 {"stored": false}` on duplicate, `202 {"stored": true}` on first store).
- `POST /logs/fallback` (`x-implementation-status: implemented-on-branch-pending-integration`, `events/canonical-port` at `992cb76`, originating in PR #49/#55): records authenticated fallback telemetry (`reason`: `timeout | error | offline`, `endpoint`, `occurredAt`) and returns `204`. The draft contract specifies timezone-aware `occurredAt`, but `FallbackLogIn` currently uses plain `datetime`; offset enforcement remains an open contract/implementation alignment item.
