"""Dependencies for the Guardian and intake routes (S2-KF-10, S2-KF-12).

Faiza's backend supplies the real stores and auth by overriding these with
`app.dependency_overrides[...]` or by replacing the bodies. Nothing here talks to a database.

Assumed record shapes (plan 6.3, GET /menu and GET/PUT /profile):
  dish    = {"id", "ingredients": [str], "allergens": [id], "traces": [{"allergenId","flag"}],
             "calories", "protein", "carbs", "fat", "fiber", "sugar", "saturatedFat"?, "updatedAt": ISO-8601}
  profile = {"allergens": [id], "dailyCalorieGoal": number, "dietType": str}
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Protocol
from zoneinfo import ZoneInfo

from guardian import load_default_rules
from fastapi import Depends, HTTPException
from pydantic import ValidationError

from app import stores
from app.auth import get_current_user_id

# PLACEHOLDER: the plan says updatedAt "decides staleness" but gives no age limit.
DISH_MAX_AGE_DAYS = 30
DAY_TZ = ZoneInfo("Asia/Karachi")  # placeholder: "today" for intake is the local calendar day


class DishStore(Protocol):
    def get(self, dish_id: str) -> dict | None: ...


class ProfileStore(Protocol):
    def get(self, user_id: str) -> dict | None: ...


class IntakeStore(Protocol):
    def consumed(self, user_id: str, day: str) -> list[dict]: ...
    def save(self, user_id: str, day: str, consumed: list[dict]) -> None: ...


class InMemoryIntakeStore:
    """Development and test store. Replace with MongoDB (S2-FM-12 makes confirm idempotent there too)."""

    def __init__(self):
        self._data: dict[tuple[str, str], list[dict]] = {}

    def consumed(self, user_id, day):
        return [dict(e) for e in self._data.get((user_id, day), [])]

    def save(self, user_id, day, consumed):
        self._data[(user_id, day)] = [dict(e) for e in consumed]


class _StoreDishAdapter:
    def get(self, dish_id: str) -> dict | None:
        try:
            dish = stores.get_dish(dish_id)
        except ValidationError:
            # An unreadable record must never look SAFE.
            return {"id": dish_id, "ingredients": [], "allergens": [], "traces": [],
                    "updatedAt": None, "malformed": True}
        if dish is None:
            return None
        return {
            "id": dish.id,
            "ingredients": list(dish.ingredients),
            "allergens": list(dish.allergen_ids),
            "traces": [],
            "legacyTraceFlags": list(dish.trace_flags),
            "lifecycleState": dish.lifecycle_state,
            "updatedAt": dish.updated_at.isoformat(),
        }


class _StoreProfileAdapter:
    def get(self, user_id: str) -> dict | None:
        try:
            profile = stores.get_profile(user_id)
        except ValidationError:
            return None
        if profile is None or not profile.profile_complete:
            return None  # the engine then answers UNAVAILABLE, never SAFE
        return {"allergens": list(profile.allergen_ids),
                "dailyCalorieGoal": profile.calorie_goal,
                "dietType": profile.diet_type}


def get_dish_store() -> DishStore:
    return _StoreDishAdapter()


def get_profile_store() -> ProfileStore:
    return _StoreProfileAdapter()


def get_user_id(user_id: str = Depends(get_current_user_id)) -> str:
    return user_id

_intake_store = InMemoryIntakeStore()


def get_intake_store() -> IntakeStore:
    return _intake_store


def get_now() -> datetime:
    return datetime.now(timezone.utc)

@lru_cache(maxsize=1)
def _load_rules() -> dict:
    return load_default_rules()


def get_rules() -> dict:
    try:
        return _load_rules()
    except (OSError, ValueError) as exc:
        # No rules means no verdict. Never fall back to an empty rule set.
        raise HTTPException(status_code=503, detail="rules_unavailable") from exc


def data_status(dish: dict, now: datetime) -> str:
    """'verified' | 'stale' | 'unverified'. Missing or unparseable updatedAt is never verified."""
    if dish.get("malformed") or dish.get("legacyTraceFlags"):
        return "unverified"
    if dish.get("lifecycleState", "live") != "live":
        return "unverified"
    raw = dish.get("updatedAt")
    try:
        ts = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return "unverified"
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    if ts > now + timedelta(days=1):  # a date in the future is a data error
        return "unverified"
    return "stale" if now - ts > timedelta(days=DISH_MAX_AGE_DAYS) else "verified"
