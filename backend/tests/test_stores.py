from datetime import datetime, timezone
import logging

import mongomock
import pytest

from app import stores
from app.schemas import Dish, LocalizedText, Nutrition, Profile, User

NOW = datetime(2026, 11, 24, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def fake_db(monkeypatch):
    db = mongomock.MongoClient().zaad
    monkeypatch.setattr(stores, "get_db", lambda: db)
    return db


def make_dish(dish_id="d1") -> Dish:
    return Dish(
        id=dish_id,
        name=LocalizedText(en="Biryani", ur=""),
        description=LocalizedText(en="Rice dish", ur=""),
        ingredients=["rice", "chicken"],
        allergen_ids=[],
        trace_flags=[],
        nutrition=Nutrition(
            calories_kcal=500, protein_g=25, carbs_g=60, fat_g=15, sugar_g=3
        ),
        category="Pakistani Food",
        thumbnail_url="t.png",
        poster_url="p.png",
        glb_url="m.glb",
        updated_at=NOW,
    )


def make_profile(user_id="u1") -> Profile:
    return Profile(
        user_id=user_id,
        allergen_ids=["milk"],
        calorie_goal=2000,
        diet_type="none",
        language="en",
        profile_complete=True,
        updated_at=NOW,
    )


def test_missing_dish_returns_none():
    assert stores.get_dish("nope") is None


def test_dish_roundtrip_and_list():
    stores.upsert_dish(make_dish("d1"))
    stores.upsert_dish(make_dish("d2"))
    assert stores.get_dish("d1").name.en == "Biryani"
    assert len(stores.list_dishes()) == 2


def test_upsert_dish_replaces_not_duplicates():
    stores.upsert_dish(make_dish("d1"))
    stores.upsert_dish(make_dish("d1"))
    assert len(stores.list_dishes()) == 1


def test_profile_roundtrip():
    assert stores.get_profile("u1") is None
    stores.save_profile(make_profile("u1"))
    assert stores.get_profile("u1").calorie_goal == 2000


def test_duplicate_email_rejected():
    stores.ensure_indexes()
    user = User(id="u1", email="A@b.com", password_hash="x", created_at=NOW)
    stores.create_user(user)
    other = User(id="u2", email="a@B.com", password_hash="y", created_at=NOW)
    with pytest.raises(stores.DuplicateEmailError):
        stores.create_user(other)


def test_duplicate_key_race_becomes_duplicate_email_error(monkeypatch):
    stores.ensure_indexes()
    user = User(id="u1", email="a@b.com", password_hash="x", created_at=NOW)
    stores.create_user(user)

    # Simulate another request winning the unique-index race after the
    # pre-check but before this request's insert.
    monkeypatch.setattr(stores, "get_user_by_email", lambda email: None)
    other = User(id="u2", email="A@B.com", password_hash="y", created_at=NOW)
    with pytest.raises(stores.DuplicateEmailError):
        stores.create_user(other)


def test_list_dishes_skips_and_logs_a_broken_record(fake_db, caplog):
    stores.upsert_dish(make_dish("good"))
    fake_db.dishes.insert_one({"id": "broken"})
    with caplog.at_level(logging.WARNING, logger="zaad"):
        result = stores.list_dishes()
    assert [d.id for d in result] == ["good"]
    assert "broken" in caplog.text
