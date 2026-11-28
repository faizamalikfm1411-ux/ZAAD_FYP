import logging

from pymongo.errors import DuplicateKeyError
from pydantic import ValidationError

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


# ---- dishes ----

def get_dish(dish_id: str) -> Dish | None:
    doc = get_db().dishes.find_one({"id": dish_id}, {"_id": 0})
    return Dish(**doc) if doc else None


def list_dishes() -> list[Dish]:
    dishes = []
    for doc in get_db().dishes.find({}, {"_id": 0}):
        try:
            dishes.append(Dish(**doc))
        except ValidationError as exc:
            log.warning("Skipping unreadable dish %s: %s", doc.get("id", "?"), exc)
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
    data = user.model_dump()
    data["email"] = user.email.lower()
    try:
        get_db().users.insert_one(data)
    except DuplicateKeyError as exc:
        raise DuplicateEmailError(user.email) from exc
