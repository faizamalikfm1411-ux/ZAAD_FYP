from datetime import datetime, timezone
import pytest
from app import stores
from app.schemas import Dish, LocalizedText, Nutrition


@pytest.fixture(autouse=True)
def live_event_dish(db, monkeypatch):
    from app.memory.store import MongoFingerprintStore
    monkeypatch.setattr("app.routes_events.get_fingerprint_store", lambda: MongoFingerprintStore(db))
    text = LocalizedText(en="Rice", ur="Test")
    stores.upsert_dish(Dish(
        id="d1", name=text, description=text, ingredients=["rice"],
        allergen_ids=[], trace_flags=[], category="Pakistani Food",
        nutrition=Nutrition(calories_kcal=100, protein_g=2, carbs_g=20, fat_g=1, fiber_g=1, sugar_g=0),
        thumbnail_url="https://example.com/t.jpg", poster_url="https://example.com/p.jpg",
        glb_url="https://example.com/m.glb", lifecycle_state="live", updated_at=datetime.now(timezone.utc),
    ))


def test_reject_unusable_events(api, db):
    headers = login(api)
    def send(**changes):
        return api.post("/events", json={**GOOD, **changes}, headers=headers)
    assert send(occurredAt="2026-11-30T12:00:00").status_code == 422
    assert send(dishId="absent").status_code == 404
    db.dishes.update_one({"id": "d1"}, {"$set": {"lifecycle_state": "draft"}})
    assert send().status_code == 404
    assert db.events.count_documents({}) == 0

GOOD = {"type": "viewed", "dishId": "d1", "occurredAt": "2026-11-30T12:00:00Z"}
FALLBACK = {"reason": "timeout", "endpoint": "/aria/message",
            "occurredAt": "2026-11-30T12:00:00Z"}
KEY = "key-12345678"


def login(api, email="a@example.com"):
    r = api.post("/auth/register", json={"email": email, "password": "correct-horse-battery"})
    return {"Authorization": f"Bearer {r.json()['token']}"}


def field_codes(response):
    return {e["field"]: e["code"] for e in response.json()["fieldErrors"]}


def test_events_require_login(api):
    r = api.post("/events", json=GOOD)
    assert r.status_code == 401
    assert r.json()["code"] == "unauthorized"


def test_event_is_stored_for_the_logged_in_user(api, db):
    headers = login(api)
    r = api.post("/events", json=GOOD, headers=headers)
    assert r.status_code == 202
    assert r.json() == {"stored": True}
    doc = db.events.find_one({})
    assert db.events.count_documents({}) == 1
    assert db.taste_fingerprints.count_documents({"user_id": doc["user_id"]}) == 1
    assert doc["type"] == "viewed"
    assert doc["dish_id"] == "d1"
    assert doc["user_id"] == db.users.find_one({"email": "a@example.com"})["id"]


def test_same_idempotency_key_is_stored_once(api, db):
    headers = {**login(api), "Idempotency-Key": KEY}
    first = api.post("/events", json=GOOD, headers=headers)
    second = api.post("/events", json=GOOD, headers=headers)
    assert first.json() == {"stored": True}
    assert second.status_code == 202
    assert second.json() == {"stored": False}
    assert db.events.count_documents({}) == 1


def test_without_a_key_every_event_is_stored(api, db):
    headers = login(api)
    api.post("/events", json=GOOD, headers=headers)
    api.post("/events", json=GOOD, headers=headers)
    assert db.events.count_documents({}) == 2


def test_two_users_may_use_the_same_key(api, db):
    one = {**login(api, "one@example.com"), "Idempotency-Key": KEY}
    two = {**login(api, "two@example.com"), "Idempotency-Key": KEY}
    assert api.post("/events", json=GOOD, headers=one).json() == {"stored": True}
    assert api.post("/events", json=GOOD, headers=two).json() == {"stored": True}
    assert db.events.count_documents({}) == 2


def test_unknown_event_type_is_invalid_choice(api):
    r = api.post("/events", json={**GOOD, "type": "clicked"}, headers=login(api))
    assert r.status_code == 422
    assert field_codes(r) == {"type": "invalid_choice"}


def test_missing_dish_id_is_required(api):
    bad = {k: v for k, v in GOOD.items() if k != "dishId"}
    r = api.post("/events", json=bad, headers=login(api))
    assert r.status_code == 422
    assert field_codes(r) == {"dishId": "required"}


def test_bad_time_is_rejected(api, db):
    r = api.post("/events", json={**GOOD, "occurredAt": "yesterday"}, headers=login(api))
    assert r.status_code == 422
    assert "occurredAt" in field_codes(r)
    assert db.events.count_documents({}) == 0


def test_too_short_idempotency_key_is_rejected(api):
    headers = {**login(api), "Idempotency-Key": "short"}
    r = api.post("/events", json=GOOD, headers=headers)
    assert r.status_code == 422
    assert field_codes(r) == {"idempotency-key": "too_short"}


def test_the_unique_index_exists(api, db):
    stores.ensure_indexes()
    names = db.events.index_information()
    assert "user_id_1_idempotency_key_1" in names


def test_fallback_log_returns_204_and_stores_one_row(api, db):
    r = api.post("/logs/fallback", json=FALLBACK, headers=login(api))
    assert r.status_code == 204
    assert r.content == b""
    assert db.fallback_logs.count_documents({}) == 1
    assert db.fallback_logs.find_one({})["reason"] == "timeout"


def test_fallback_log_needs_login(api):
    assert api.post("/logs/fallback", json=FALLBACK).status_code == 401


def test_fallback_reason_must_be_known(api):
    r = api.post("/logs/fallback", json={**FALLBACK, "reason": "bored"}, headers=login(api))
    assert r.status_code == 422
    assert field_codes(r) == {"reason": "invalid_choice"}