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

from backend.guardian import load_default_rules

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


def get_dish_store() -> DishStore:
    raise NotImplementedError("override get_dish_store with the real dish repository")


def get_profile_store() -> ProfileStore:
    raise NotImplementedError("override get_profile_store with the real profile repository")


def get_user_id() -> str:
    raise NotImplementedError("override get_user_id with the authenticated user (S2-FM-07)")


_intake_store = InMemoryIntakeStore()


def get_intake_store() -> IntakeStore:
    return _intake_store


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
