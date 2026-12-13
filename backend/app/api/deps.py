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

from pymongo.errors import DuplicateKeyError

from app import stores
from app.aria.fallback_log import FallbackLogStore, MongoFallbackLogStore
from app.auth import get_current_user_id
from app.config import settings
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
    def add(self, user_id: str, day: str, entry: dict) -> bool: ...
    def remove(self, user_id: str, day: str, confirmation_id: str) -> bool: ...


class InMemoryIntakeStore:
    """Development and test store. Replace with MongoDB (S2-FM-12 makes confirm idempotent there too)."""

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
    """One document per user per day in the `intake` collection (unique index on user_id + day, see
    stores.ensure_indexes). add and remove are single atomic MongoDB operations, so two requests with the same
    confirmationId can never both count (S2-FM-12, FR-HLT-06)."""

    def _coll(self):
        return stores.get_db().intake

    def consumed(self, user_id, day):
        doc = self._coll().find_one({"user_id": user_id, "day": day}, {"_id": 0})
        return [dict(e) for e in (doc or {}).get("consumed", [])]

    def save(self, user_id, day, consumed):
        self._coll().replace_one({"user_id": user_id, "day": day},
                                 {"user_id": user_id, "day": day, "consumed": consumed}, upsert=True)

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
        r = self._coll().update_one({"user_id": user_id, "day": day, "consumed.confirmationId": confirmation_id},
                                    {"$pull": {"consumed": {"confirmationId": confirmation_id}}})
        return r.modified_count == 1


def get_dish_store() -> DishStore:
    return StoreDishes()


def get_profile_store() -> ProfileStore:
    return StoreProfiles()


get_user_id = get_current_user_id  # Bearer token -> user id (app.auth); tests override it


def get_intake_store() -> IntakeStore:
    return MongoIntakeStore()


def get_fingerprint_store():
    """Taste-memory store placeholder (memory/ChromaDB is out of scope for PR #2; ARIA ranks without taste)."""
    return None


def get_fallback_log_store() -> FallbackLogStore | None:
    """Optional structured fallback-log store (FR-FBK-09).

    Uses MongoDB when MONGODB_URI is configured and degrades cleanly to None when unconfigured,
    so ARIA never attempts a live connection in offline environments or crashes on logging.
    """
    if not settings.mongodb_uri.strip():
        return None
    return MongoFallbackLogStore()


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
