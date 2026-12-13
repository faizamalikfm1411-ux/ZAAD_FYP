
import logging
import uuid
from datetime import datetime, timezone

from pydantic import ValidationError
from pymongo.errors import DuplicateKeyError

from app.db import get_db
from app.schemas import Dish, Profile, User

log = logging.getLogger("zaad")


class DuplicateEmailError(ValueError):
    pass


def ensure_indexes() -> None:
    db = get_db()
    db.users.create_index("email", unique=True)
    db.profiles.create_index("user_id", unique=True)
    db.dishes.create_index("id", unique=True)
    db.intake.create_index([("user_id", 1), ("day", 1)], unique=True)
    db.events.create_index([("user_id", 1), ("idempotency_key", 1)], unique=True)
    db.events.create_index([("user_id", 1), ("occurred_at", 1)])


# ---- dishes ----

def get_dish(dish_id: str) -> Dish | None:
    doc = get_db().dishes.find_one({"id": dish_id}, {"_id": 0})
    return Dish(**doc) if doc else None


def list_dishes() -> list[Dish]:
    docs = get_db().dishes.find({}, {"_id": 0})
    dishes: list[Dish] = []
    for d in docs:
        try:
            dishes.append(Dish(**d))
        except ValidationError as exc:
            log.warning("Skipping unreadable dish record %r: %s", d.get("id"), exc)
    return dishes


def upsert_dish(dish: Dish) -> None:
    get_db().dishes.replace_one({"id": dish.id}, dish.model_dump(), upsert=True)


# ---- profiles ----

def get_profile(user_id: str) -> Profile | None:
    doc = get_db().profiles.find_one({"user_id": user_id}, {"_id": 0})
    return Profile(**doc) if doc else None


def save_profile(profile: Profile) -> None:
    get_db().profiles.replace_one(
        {"user_id": profile.user_id}, profile.model_dump(), upsert=True
    )


# ---- users ----

def get_user_by_email(email: str) -> User | None:
    doc = get_db().users.find_one({"email": email.lower()}, {"_id": 0})
    return User(**doc) if doc else None


def create_user(user: User) -> None:
    if get_user_by_email(user.email) is not None:
        raise DuplicateEmailError(user.email)
    data = user.model_dump()
    data["email"] = user.email.lower()
    get_db().users.insert_one(data)


# ---- events and fallback logs ----

def add_event(user_id: str, event_type: str, dish_id: str, occurred_at: datetime,
              idempotency_key: str | None) -> bool:
    """Store one event. Returns False if the same idempotency key was stored before."""
    doc = {
        "user_id": user_id,
        "type": event_type,
        "dish_id": dish_id,
        "occurred_at": occurred_at,
        "received_at": datetime.now(timezone.utc),
        # Without a key every event gets its own random one, so it is never a duplicate.
        "idempotency_key": idempotency_key or f"auto-{uuid.uuid4().hex}",
    }
    try:
        get_db().events.insert_one(doc)
    except DuplicateKeyError:
        return False
    return True


def list_events(user_id: str) -> list[dict]:
    """Return one user's stored events in chronological order (uses user_id + occurred_at index)."""
    cursor = (
        get_db()
        .events.find({"user_id": user_id}, {"_id": 0})
        .sort([("occurred_at", 1), ("received_at", 1)])
    )
    return list(cursor)


def add_fallback_log(user_id: str, reason: str, endpoint: str, occurred_at: datetime) -> None:
    get_db().fallback_logs.insert_one({
        "user_id": user_id,
        "reason": reason,
        "endpoint": endpoint,
        "occurred_at": occurred_at,
        "received_at": datetime.now(timezone.utc),
    })
