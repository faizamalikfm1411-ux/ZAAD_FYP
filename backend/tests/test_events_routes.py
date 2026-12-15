from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app import stores
from app.main import app
from app.schemas import Dish, LocalizedText, Nutrition

GOOD = {"type": "viewed", "dishId": "d1", "occurredAt": "2026-11-30T12:00:00Z"}
FALLBACK = {
    "reason": "timeout",
    "endpoint": "/aria/message",
    "occurredAt": "2026-11-30T12:00:00Z",
}
KEY = "key-12345678"


def _seed_live_dish(dish_id: str = "d1", state: str = "live") -> None:
    stores.upsert_dish(
        Dish(
            id=dish_id,
            name=LocalizedText(en="Test Dish", ur="ٹیسٹ ڈش"),
            description=LocalizedText(en="Test description", ur="ٹیسٹ تفصیل"),
            ingredients=["rice", "chicken"],
            ingredients_ur=["چاول", "چکن"],
            allergen_ids=[],
            trace_flags=[],
            nutrition=Nutrition(
                calories_kcal=450,
                protein_g=20,
                carbs_g=50,
                fat_g=10,
                fiber_g=2,
                sugar_g=3,
            ),
            category="Pakistani Food",
            thumbnail_url="https://example.com/t.jpg",
            poster_url="https://example.com/p.jpg",
            glb_url="https://example.com/m.glb",
            lifecycle_state=state,
            updated_at=datetime(2026, 12, 8, 0, 0, tzinfo=timezone.utc),
        )
    )


def login(api, email="a@example.com"):
    r = api.post("/auth/register", json={"email": email, "password": "correct-horse-battery"})
    return {"Authorization": f"Bearer {r.json()['token']}"}


def field_codes(response):
    return {e["field"]: e["code"] for e in response.json()["fieldErrors"]}


def test_events_require_login_and_invalid_token_returns_401_with_detail(api):
    r = api.post("/events", json=GOOD)
    assert r.status_code == 401
    assert r.json()["code"] == "unauthorized"
    assert r.json()["detail"] == "Not authenticated"

    bad = api.post("/events", json=GOOD, headers={"Authorization": "Bearer not-a-jwt"})
    assert bad.status_code == 401
    assert bad.json()["code"] == "unauthorized"
    assert bad.json()["detail"] == "Invalid or expired token"


def test_event_is_stored_for_the_logged_in_user_in_utc(api, db):
    _seed_live_dish("d1")
    headers = login(api)
    r = api.post("/events", json=GOOD, headers=headers)
    assert r.status_code == 202
    assert r.json() == {"stored": True}
    doc = db.events.find_one({})
    assert db.events.count_documents({}) == 1
    assert doc["type"] == "viewed"
    assert doc["dish_id"] == "d1"
    assert doc["user_id"] == db.users.find_one({"email": "a@example.com"})["id"]
    stored_ts = doc["occurred_at"]
    if stored_ts.tzinfo is None:
        stored_ts = stored_ts.replace(tzinfo=timezone.utc)
    assert stored_ts == datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)


def test_offset_aware_timestamp_is_converted_and_stored_as_utc(api, db):
    _seed_live_dish("d1")
    headers = login(api)
    r = api.post(
        "/events",
        json={**GOOD, "occurredAt": "2026-11-30T17:00:00+05:00"},
        headers=headers,
    )
    assert r.status_code == 202
    assert r.json() == {"stored": True}
    doc = db.events.find_one({})
    stored_ts = doc["occurred_at"]
    if stored_ts.tzinfo is None:
        stored_ts = stored_ts.replace(tzinfo=timezone.utc)
    assert stored_ts == datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)


def test_naive_timestamp_returns_422_timezone_aware_and_stores_nothing(api, db):
    _seed_live_dish("d1")
    r = api.post(
        "/events",
        json={**GOOD, "occurredAt": "2026-11-30T12:00:00"},
        headers=login(api),
    )
    assert r.status_code == 422
    assert field_codes(r) == {"occurredAt": "timezone_aware"}
    assert db.events.count_documents({}) == 0


def test_unknown_dish_returns_404_dish_not_found_and_stores_nothing(api, db):
    r = api.post("/events", json={**GOOD, "dishId": "missing-dish"}, headers=login(api))
    assert r.status_code == 404
    assert r.json() == {"code": "dish_not_found", "message": "Dish not found", "fieldErrors": []}
    assert db.events.count_documents({}) == 0


def test_draft_dish_returns_404_dish_not_found_and_stores_nothing(api, db):
    _seed_live_dish("d-draft", state="draft")
    r = api.post("/events", json={**GOOD, "dishId": "d-draft"}, headers=login(api))
    assert r.status_code == 404
    assert r.json() == {"code": "dish_not_found", "message": "Dish not found", "fieldErrors": []}
    assert db.events.count_documents({}) == 0


def test_malformed_stored_dish_returns_404_and_stores_nothing(api, db):
    db.dishes.insert_one({"id": "d-bad", "lifecycle_state": "live"})
    r = api.post("/events", json={**GOOD, "dishId": "d-bad"}, headers=login(api))
    assert r.status_code == 404
    assert r.json() == {"code": "dish_not_found", "message": "Dish not found", "fieldErrors": []}
    assert db.events.count_documents({}) == 0


def test_simulated_database_error_returns_500_never_404(api, db, monkeypatch):
    headers = login(api)

    def boom(_dish_id: str):
        raise RuntimeError("simulated atlas failure")

    monkeypatch.setattr(stores, "get_dish", boom)
    with TestClient(app, raise_server_exceptions=False) as err_client:
        r = err_client.post("/events", json=GOOD, headers=headers)
    assert r.status_code == 500
    assert db.events.count_documents({}) == 0


def test_same_idempotency_key_is_stored_once(api, db):
    _seed_live_dish("d1")
    headers = {**login(api), "Idempotency-Key": KEY}
    first = api.post("/events", json=GOOD, headers=headers)
    second = api.post("/events", json=GOOD, headers=headers)
    assert first.status_code == 202 and first.json() == {"stored": True}
    assert second.status_code == 202 and second.json() == {"stored": False}
    assert db.events.count_documents({}) == 1


def test_without_a_key_every_event_is_stored(api, db):
    _seed_live_dish("d1")
    headers = login(api)
    assert api.post("/events", json=GOOD, headers=headers).status_code == 202
    assert api.post("/events", json=GOOD, headers=headers).status_code == 202
    assert db.events.count_documents({}) == 2


def test_two_users_may_use_the_same_key(api, db):
    _seed_live_dish("d1")
    one = {**login(api, "one@example.com"), "Idempotency-Key": KEY}
    two = {**login(api, "two@example.com"), "Idempotency-Key": KEY}
    assert api.post("/events", json=GOOD, headers=one).json() == {"stored": True}
    assert api.post("/events", json=GOOD, headers=two).json() == {"stored": True}
    assert db.events.count_documents({}) == 2


def test_unknown_event_type_is_invalid_choice(api):
    _seed_live_dish("d1")
    r = api.post("/events", json={**GOOD, "type": "clicked"}, headers=login(api))
    assert r.status_code == 422
    assert field_codes(r) == {"type": "invalid_choice"}


def test_missing_dish_id_is_required(api):
    bad = {k: v for k, v in GOOD.items() if k != "dishId"}
    r = api.post("/events", json=bad, headers=login(api))
    assert r.status_code == 422
    assert field_codes(r) == {"dishId": "required"}


def test_bad_time_is_rejected(api, db):
    _seed_live_dish("d1")
    r = api.post("/events", json={**GOOD, "occurredAt": "yesterday"}, headers=login(api))
    assert r.status_code == 422
    assert "occurredAt" in field_codes(r)
    assert db.events.count_documents({}) == 0


@pytest.mark.parametrize("bad_key", ["short", "x" * 101])
def test_bad_idempotency_key_length_is_rejected_with_422(api, bad_key):
    _seed_live_dish("d1")
    headers = {**login(api), "Idempotency-Key": bad_key}
    r = api.post("/events", json=GOOD, headers=headers)
    assert r.status_code == 422
    assert "idempotency-key" in field_codes(r)


def test_unique_and_query_indexes_created_and_survive_restart(api, db):
    # First lifespan creates indexes; simulate restart with a second TestClient(app) on same db.
    with TestClient(app):
        pass
    events_idx = db.events.index_information()
    assert "user_id_1_idempotency_key_1" in events_idx
    assert events_idx["user_id_1_idempotency_key_1"]["unique"] is True
    assert "user_id_1_occurred_at_1" in events_idx
    fp_idx = db.taste_fingerprints.index_information()
    assert "user_id_1" in fp_idx
    assert fp_idx["user_id_1"]["unique"] is True
    intake_idx = db.intake.index_information()
    assert "user_id_1_day_1" in intake_idx
    assert intake_idx["user_id_1_day_1"]["unique"] is True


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
