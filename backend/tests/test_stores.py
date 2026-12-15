from datetime import datetime, timezone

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
            calories_kcal=500, protein_g=25, carbs_g=60, fat_g=15, fiber_g=2, sugar_g=3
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
    user = User(id="u1", email="A@b.com", password_hash="x", created_at=NOW)
    stores.create_user(user)
    other = User(id="u2", email="a@B.com", password_hash="y", created_at=NOW)
    with pytest.raises(stores.DuplicateEmailError):
        stores.create_user(other)


def test_ensure_indexes_creates_intake_unique_index(fake_db):
    stores.ensure_indexes()
    info = fake_db.intake.index_information()
    assert any(
        v.get("unique") and [k for k, _ in v["key"]] == ["user_id", "day"]
        for v in info.values()
    )


def test_list_dishes_skips_unreadable_record(fake_db):
    stores.upsert_dish(make_dish("good"))
    fake_db.dishes.insert_one({"id": "broken"})
    assert [d.id for d in stores.list_dishes()] == ["good"]


def test_list_events_returns_chronological_user_scoped_events():
    stores.ensure_indexes()
    assert stores.list_events("u1") == []

    t_late = datetime(2026, 11, 25, 14, 0, tzinfo=timezone.utc)
    t_early = datetime(2026, 11, 25, 9, 0, tzinfo=timezone.utc)
    assert stores.add_event("u1", "consumed", "d2", t_late, "key-late-0001") is True
    assert stores.add_event("u1", "viewed", "d1", t_early, "key-early-001") is True
    assert stores.add_event("u1", "viewed", "d1", t_early, "key-early-001") is False  # duplicate
    assert stores.add_event("u2", "selected", "d3", t_early, "key-other-001") is True

    u1_events = stores.list_events("u1")
    assert [e["dish_id"] for e in u1_events] == ["d1", "d2"]
    assert [e["type"] for e in u1_events] == ["viewed", "consumed"]
    assert all("_id" not in e for e in u1_events)
    assert all(e["user_id"] == "u1" for e in u1_events)
    assert u1_events[0]["idempotency_key"] == "key-early-001"

    u2_events = stores.list_events("u2")
    assert [e["dish_id"] for e in u2_events] == ["d3"]


def test_ensure_indexes_creates_events_and_taste_fingerprints_indexes(fake_db):
    stores.ensure_indexes()
    events_idx = fake_db.events.index_information()
    assert "user_id_1_idempotency_key_1" in events_idx
    assert events_idx["user_id_1_idempotency_key_1"]["unique"] is True
    assert "user_id_1_occurred_at_1" in events_idx
    fp_idx = fake_db.taste_fingerprints.index_information()
    assert "user_id_1" in fp_idx
    assert fp_idx["user_id_1"]["unique"] is True