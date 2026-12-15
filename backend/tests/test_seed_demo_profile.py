"""Tests for S4-FM-27 five-session demo profile seed script (FR-PROF-10/11, FR-MEM-07).

All fixtures and seed records here are test data, not verified restaurant data.
"""
from __future__ import annotations

import json

import pytest

from app import stores
from scripts.seed_demo_profile import (
    DEFAULT_DISHES_FILE,
    DEFAULT_FILE,
    load_demo_profile,
    main,
    seed_demo_profile,
)
from scripts.seed_dishes import SeedError


def write_json(tmp_path, data, name="demo.json"):
    p = tmp_path / name
    p.write_text(json.dumps(data), encoding="utf-8")
    return p


@pytest.fixture()
def staging_db(db, monkeypatch):
    sdb = db.client["zaad_staging"]
    monkeypatch.setattr("scripts.seed_demo_profile.get_db", lambda: sdb)
    monkeypatch.setattr(stores, "get_db", lambda: sdb)
    return sdb


def test_default_demo_fixture_is_valid_test_data_with_five_sessions():
    parsed = load_demo_profile(DEFAULT_FILE, dishes_path=DEFAULT_DISHES_FILE)
    assert parsed["test_data"] is True
    assert parsed["session_count"] == 5
    assert len(parsed["events"]) >= 5
    assert parsed["profile"]["allergen_ids"] == ["nuts", "sesame"]


def test_dry_run_validates_without_password_or_database_writes(staging_db, capsys):
    code = main(["--dry-run"])
    assert code == 0
    assert "DRY RUN OK" in capsys.readouterr().out
    assert staging_db.users.count_documents({}) == 0
    assert staging_db.profiles.count_documents({}) == 0
    assert staging_db.events.count_documents({}) == 0


def test_seed_demo_profile_refuses_to_write_to_zaad_database(db, monkeypatch):
    assert db.name == "zaad"
    monkeypatch.setattr("scripts.seed_demo_profile.get_db", lambda: db)
    monkeypatch.setattr(stores, "get_db", lambda: db)
    with pytest.raises(SeedError, match="zaad"):
        seed_demo_profile(DEFAULT_FILE, password="demo-test-password", dishes_path=DEFAULT_DISHES_FILE)
    assert db.users.count_documents({}) == 0
    assert db.profiles.count_documents({}) == 0
    assert db.events.count_documents({}) == 0


def test_seed_demo_profile_is_idempotent_uses_add_event_and_marks_profile_complete(staging_db, monkeypatch):
    calls = []
    real_add_event = stores.add_event

    def spy_add_event(user_id, event_type, dish_id, occurred_at, idempotency_key):
        calls.append((user_id, event_type, dish_id, idempotency_key))
        return real_add_event(user_id, event_type, dish_id, occurred_at, idempotency_key)

    monkeypatch.setattr(stores, "add_event", spy_add_event)

    first = seed_demo_profile(DEFAULT_FILE, password="demo-test-password", dishes_path=DEFAULT_DISHES_FILE)
    second = seed_demo_profile(DEFAULT_FILE, password="demo-test-password", dishes_path=DEFAULT_DISHES_FILE)

    assert first["sessions"] == 5
    assert first["events_inserted"] == first["events_total"]
    assert second["events_inserted"] == 0
    assert len(calls) == 2 * first["events_total"]
    assert staging_db.users.count_documents({}) == 1
    assert staging_db.profiles.count_documents({}) == 1
    assert staging_db.events.count_documents({}) == first["events_total"]

    profile = stores.get_profile(first["user_id"])
    assert profile is not None
    assert profile.profile_complete is True
    assert profile.calorie_goal == 2000


def test_demo_user_can_log_in_and_call_profile_endpoint(api, staging_db):
    seed_demo_profile(DEFAULT_FILE, password="demo-test-password", dishes_path=DEFAULT_DISHES_FILE)
    login = api.post("/auth/login", json={"email": "demo.customer@example.com", "password": "demo-test-password"})
    assert login.status_code == 200
    assert login.json()["profileComplete"] is True
    prof = api.get("/profile", headers={"Authorization": f"Bearer {login.json()['token']}"})
    assert prof.status_code == 200
    assert prof.json()["allergenIds"] == ["nuts", "sesame"]


def test_rejects_fewer_than_five_sessions(tmp_path):
    bad = json.loads(DEFAULT_FILE.read_text(encoding="utf-8"))
    bad["sessions"] = bad["sessions"][:4]
    with pytest.raises(SeedError, match="at least 5"):
        load_demo_profile(write_json(tmp_path, bad), dishes_path=DEFAULT_DISHES_FILE)


def test_rejects_unknown_allergen_id_and_unknown_dish_id(tmp_path):
    bad = json.loads(DEFAULT_FILE.read_text(encoding="utf-8"))
    bad["profile"]["allergen_ids"] = ["peanuts"]
    bad["sessions"][0]["events"][0]["dish_id"] = "nonexistent-dish"
    with pytest.raises(SeedError) as exc:
        load_demo_profile(write_json(tmp_path, bad), dishes_path=DEFAULT_DISHES_FILE)
    msg = str(exc.value)
    assert "unknown allergen id" in msg
    assert "nonexistent-dish" in msg


def test_rejects_consuming_a_dish_with_profile_allergen(tmp_path):
    bad = json.loads(DEFAULT_FILE.read_text(encoding="utf-8"))
    bad["sessions"][1]["events"][1]["type"] = "consumed"
    with pytest.raises(SeedError, match="conflicts with profile allergens"):
        load_demo_profile(write_json(tmp_path, bad), dishes_path=DEFAULT_DISHES_FILE)


def test_requires_password_when_writing(staging_db):
    with pytest.raises(SeedError, match="password"):
        seed_demo_profile(DEFAULT_FILE, password="short", dishes_path=DEFAULT_DISHES_FILE)
