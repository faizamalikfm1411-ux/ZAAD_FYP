"""Dependencies for the Guardian and intake routes (S2-KF-10, S2-KF-12).

Wired to Faiza's stores (app.stores) and auth (app.auth). Tests override these with
`app.dependency_overrides[...]`.

Shapes used by the Guardian and calorie code (built from app.schemas by dish_to_engine / profile_to_engine):
  dish    = {"id", "ingredients": [str], "allergens": [id], "traces": [{"allergenId","flag"}],
             "calories", "protein", "carbs", "fat", "fiber", "sugar", "saturatedFat"?, "updatedAt": ISO-8601}
  profile = {"allergens": [id], "dailyCalorieGoal": number, "dietType": str}
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Protocol
from zoneinfo import ZoneInfo

from app import stores
from app.auth import get_current_user_id
from app.guardian import load_default_rules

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


class InMemoryIntakeStore:
    """Development and test store. Replace with MongoDB (S2-FM-12 makes confirm idempotent there too)."""

    def __init__(self):
        self._data: dict[tuple[str, str], list[dict]] = {}

    def consumed(self, user_id, day):
        return [dict(e) for e in self._data.get((user_id, day), [])]

    def save(self, user_id, day, consumed):
        self._data[(user_id, day)] = [dict(e) for e in consumed]


def dish_to_engine(d) -> dict:
    """Faiza's Dish model (app.schemas) -> the dict shape the Guardian, calorie, recommend and ARIA code use."""
    n = d.nutrition
    category = getattr(d, "category", None)
    return {"id": d.id, "nameEn": d.name.en, "nameUr": d.name.ur, "category": category,
            "ingredients": list(d.ingredients), "allergens": list(d.allergen_ids), "traceFlags": list(d.trace_flags),
            "calories": n.calories_kcal, "protein": n.protein_g, "carbs": n.carbs_g, "fat": n.fat_g,
            "sugar": n.sugar_g, "updatedAt": d.updated_at.isoformat()}


def profile_to_engine(p) -> dict | None:
    """An incomplete profile counts as no profile: the Guardian then answers UNAVAILABLE, never SAFE."""
    if not p.profile_complete:
        return None
    return {"allergens": list(p.allergen_ids), "dailyCalorieGoal": p.calorie_goal, "dietType": p.diet_type}


class StoreDishes:
    def get(self, dish_id):
        d = stores.get_dish(dish_id)
        return None if d is None else dish_to_engine(d)

    def all(self):
        return [dish_to_engine(d) for d in stores.list_dishes()]


class StoreProfiles:
    def get(self, user_id):
        p = stores.get_profile(user_id)
        return None if p is None else profile_to_engine(p)


class MongoIntakeStore:
    """One document per user per day in the `intake` collection. TODO S2-FM-12: make confirm atomic."""

    def consumed(self, user_id, day):
        doc = stores.get_db().intake.find_one({"user_id": user_id, "day": day}, {"_id": 0})
        return [dict(e) for e in (doc or {}).get("consumed", [])]

    def save(self, user_id, day, consumed):
        stores.get_db().intake.replace_one({"user_id": user_id, "day": day},
                                           {"user_id": user_id, "day": day, "consumed": consumed}, upsert=True)


def get_dish_store() -> DishStore:
    return StoreDishes()


def get_profile_store() -> ProfileStore:
    return StoreProfiles()


get_user_id = get_current_user_id  # Bearer token -> user id (app.auth); tests override it


def get_intake_store() -> IntakeStore:
    return MongoIntakeStore()


@lru_cache(maxsize=1)
def _memory_store():
    from app.memory.store import default_store
    return default_store()


def get_fingerprint_store():
    """The taste-memory store, or None when it cannot be opened. ARIA then ranks without taste."""
    try:
        return _memory_store()
    except Exception:
        return None


def get_llm_provider():
    """The configured LLM provider, or None when there is none. ARIA then answers with the rule-based fallback."""
    from app import llm
    try:
        return llm.get_provider()
    except llm.LLMUnavailable:
        return None


def get_now() -> datetime:
    return datetime.now(timezone.utc)


@lru_cache(maxsize=1)
def get_rules() -> dict:
    return load_default_rules()


def data_status(dish: dict, now: datetime) -> str:
    """'verified' | 'stale' | 'unverified'. Missing or unparseable updatedAt is never verified."""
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
