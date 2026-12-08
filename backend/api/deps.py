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
from typing import Callable, Protocol
from zoneinfo import ZoneInfo

from guardian import load_default_rules
from fastapi import Depends, HTTPException
from pydantic import ValidationError
from pymongo.errors import DuplicateKeyError

from app import stores
from app.auth import get_current_user_id

# PLACEHOLDER: the plan says updatedAt "decides staleness" but gives no age limit.
DISH_MAX_AGE_DAYS = 30
DAY_TZ = ZoneInfo("Asia/Karachi")  # placeholder: "today" for intake is the local calendar day


class DishStore(Protocol):
    def get(self, dish_id: str) -> dict | None: ...
    def all(self) -> list[dict]: ...


class ProfileStore(Protocol):
    def get(self, user_id: str) -> dict | None: ...


class IntakeStore(Protocol):
    def consumed(self, user_id: str, day: str) -> list[dict]: ...
    def save(self, user_id: str, day: str, consumed: list[dict]) -> None: ...
    def add(self, user_id: str, day: str, entry: dict) -> bool: ...
    def remove(self, user_id: str, day: str, confirmation_id: str) -> bool: ...


class InMemoryIntakeStore:
    """Development and test store. Production uses MongoIntakeStore (S2-FM-12)."""

    def __init__(self):
        self._data: dict[tuple[str, str], list[dict]] = {}

    def consumed(self, user_id, day):
        return [dict(e) for e in self._data.get((user_id, day), [])]

    def save(self, user_id, day, consumed):
        self._data[(user_id, day)] = [dict(e) for e in consumed]

    def add(self, user_id, day, entry):
        """True if the entry was added, False if its confirmationId is already stored."""
        rows = self._data.setdefault((user_id, day), [])
        if any(e["confirmationId"] == entry["confirmationId"] for e in rows):
            return False
        rows.append(dict(entry))
        return True

    def remove(self, user_id, day, confirmation_id):
        rows = self._data.get((user_id, day), [])
        kept = [e for e in rows if e["confirmationId"] != confirmation_id]
        self._data[(user_id, day)] = kept
        return len(kept) != len(rows)


class MongoIntakeStore:
    """One document per user per day in the `intake` collection (unique index on user_id + day, see
    stores.ensure_indexes). add and remove are single atomic MongoDB operations, so two requests with the same
    confirmationId can never both count (S2-FM-12, FR-HLT-06)."""

    def _coll(self):
        return stores.get_db().intake

    def consumed(self, user_id, day):
        doc = self._coll().find_one({"user_id": user_id, "day": day}, {"_id": 0})
        return [dict(e) for e in (doc or {}).get("consumed", [])]

    def save(self, user_id, day, consumed):
        self._coll().replace_one(
            {"user_id": user_id, "day": day},
            {"user_id": user_id, "day": day, "consumed": consumed},
            upsert=True,
        )

    def add(self, user_id, day, entry):
        coll = self._coll()
        not_yet = {"user_id": user_id, "day": day, "consumed.confirmationId": {"$ne": entry["confirmationId"]}}
        push = {"$push": {"consumed": dict(entry)}}
        if coll.update_one(not_yet, push).modified_count == 1:
            return True
        try:  # no document for this user and day yet, or the key is already there
            coll.insert_one({"user_id": user_id, "day": day, "consumed": [dict(entry)]})
            return True
        except DuplicateKeyError:  # the document exists: either the key is already stored, or we lost a race
            return coll.update_one(not_yet, push).modified_count == 1

    def remove(self, user_id, day, confirmation_id):
        r = self._coll().update_one(
            {"user_id": user_id, "day": day, "consumed.confirmationId": confirmation_id},
            {"$pull": {"consumed": {"confirmationId": confirmation_id}}},
        )
        return r.modified_count == 1


def _dish_to_dict(dish) -> dict:
    n = dish.nutrition
    return {
        "id": dish.id,
        "nameEn": dish.name.en,
        "nameUr": dish.name.ur,
        "category": dish.category,
        "ingredients": list(dish.ingredients),
        "allergens": list(dish.allergen_ids),
        "traces": [],
        "traceFlags": list(dish.trace_flags),
        "calories": n.calories_kcal,
        "protein": n.protein_g,
        "carbs": n.carbs_g,
        "fat": n.fat_g,
        "fiber": n.fiber_g,
        "sugar": n.sugar_g,
        "lifecycleState": dish.lifecycle_state,
        "updatedAt": dish.updated_at.isoformat(),
    }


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
        return _dish_to_dict(dish)

    def all(self) -> list[dict]:
        return [_dish_to_dict(d) for d in stores.list_dishes()]


class _StoreProfileAdapter:
    def get(self, user_id: str) -> dict | None:
        try:
            profile = stores.get_profile(user_id)
        except ValidationError:
            return None
        if profile is None or not profile.profile_complete:
            return None  # the engine then answers UNAVAILABLE, never SAFE
        return {
            "allergens": list(profile.allergen_ids),
            "dailyCalorieGoal": profile.calorie_goal,
            "dietType": profile.diet_type,
            "language": profile.language,
        }


def get_recommendation_ranker() -> Callable | None:
    """Optional pluggable ranker hook so Khansa's ranking module can plug in later without route changes."""
    return None


def get_dish_store() -> DishStore:
    return _StoreDishAdapter()


def get_profile_store() -> ProfileStore:
    return _StoreProfileAdapter()


def get_user_id(user_id: str = Depends(get_current_user_id)) -> str:
    return user_id


def get_intake_store() -> IntakeStore:
    return MongoIntakeStore()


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
    if dish.get("malformed"):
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
