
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
    db.taste_fingerprints.create_index("user_id", unique=True)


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


# ---- events & fallback logs ----

def add_event(
    user_id: str,
    event_type: str,
    dish_id: str,
    occurred_at: datetime,
    idempotency_key: str | None,
) -> bool:
    """Insert a user dish event; return False on duplicate (user_id, idempotency_key)."""
    ts = (
        occurred_at.astimezone(timezone.utc)
        if occurred_at.tzinfo
        else occurred_at.replace(tzinfo=timezone.utc)
    )
    doc = {
        "user_id": user_id,
        "type": event_type,
        "dish_id": dish_id,
        "occurred_at": ts,
        "received_at": datetime.now(timezone.utc),
        "idempotency_key": idempotency_key or f"auto-{uuid.uuid4().hex}",
    }
    try:
        get_db().events.insert_one(doc)
    except DuplicateKeyError:
        return False
    return True


def list_events(user_id: str) -> list[dict]:
    """Return all events for a user in chronological order without _id."""
    return list(
        get_db()
        .events.find({"user_id": user_id}, {"_id": 0})
        .sort("occurred_at", 1)
    )


def add_fallback_log(
    user_id: str,
    reason: str,
    endpoint: str,
    occurred_at: datetime,
) -> None:
    """Persist a client fallback telemetry log entry."""
    get_db().fallback_logs.insert_one(
        {
            "user_id": user_id,
            "reason": reason,
            "endpoint": endpoint,
            "occurred_at": occurred_at,
            "received_at": datetime.now(timezone.utc),
        }
    )
