"""Taste memory (FR-MEM-01 to 07, S4-KF-21, S4-KF-22): fingerprint derivation, MongoDB persistence,
MongoEventLog snake_case<->camelCase adapter, rebuild hook, and storage-neutral edge cases."""
import itertools
import json
import sys
import uuid
from datetime import datetime, timezone

import mongomock
import pytest
from pymongo.errors import DuplicateKeyError

from app.memory import (
    EventError,
    InMemoryEventLog,
    InMemoryFingerprintStore,
    MongoEventLog,
    MongoFingerprintStore,
    default_store,
    derive_fingerprint,
    empty_fingerprint,
    get_fingerprint,
    rebuild_fingerprint,
    record_event,
    to_vector,
    validate_event,
)
from app.memory.fingerprint import CATEGORIES, VECTOR_DIM

DISHES = {
    "bir": {"id": "bir", "category": "Pakistani Food", "calories": 650, "spiceLevel": 3},
    "kar": {"id": "kar", "category": "Pakistani Food", "calories": 550, "spiceLevel": 2},
    "bur": {"id": "bur", "category": "Fast Food", "calories": 720},
    "gul": {"id": "gul", "category": "Desserts", "calories": 300, "spiceLevel": 0},
}
get_dish = DISHES.get


def ev(t, d, at="2026-11-24T12:00:00Z", **k):
    return {"type": t, "dishId": d, "occurredAt": at, **k}


def _make_pr55_event_store(db):
    """Exact PR #49/#55 MongoDB events collection contract (snake_case + unique & chronological indexes)."""
    db.events.create_index([("user_id", 1), ("idempotency_key", 1)], unique=True)
    db.events.create_index([("user_id", 1), ("occurred_at", 1)])

    def add_event(user_id: str, event_type: str, dish_id: str, occurred_at: datetime,
                  idempotency_key: str | None) -> bool:
        doc = {
            "user_id": user_id,
            "type": event_type,
            "dish_id": dish_id,
            "occurred_at": occurred_at,
            "received_at": datetime.now(timezone.utc),
            "idempotency_key": idempotency_key or f"auto-{uuid.uuid4().hex}",
        }
        try:
            db.events.insert_one(doc)
        except DuplicateKeyError:
            return False
        return True

    def list_events(user_id: str) -> list[dict]:
        cursor = (
            db.events.find({"user_id": user_id}, {"_id": 0})
            .sort([("occurred_at", 1), ("received_at", 1)])
        )
        return list(cursor)

    return add_event, list_events


# ---- storage-neutral fingerprint derivation ----
def test_no_history_is_empty_not_a_default_taste():
    fp = derive_fingerprint([], get_dish)
    assert fp == empty_fingerprint()
    assert fp["topCuisine"] is None and fp["portion"] is None and fp["spice"]["level"] is None


def test_cuisine_preference_follows_weighted_events():
    fp = derive_fingerprint([ev("viewed", "bir"), ev("consumed", "bir"), ev("selected", "gul")], get_dish)
    assert fp["topCuisine"] == "Pakistani Food"
    assert fp["cuisine"]["Pakistani Food"] == pytest.approx(4 / 6, abs=1e-3)
    assert fp["cuisine"]["Desserts"] == pytest.approx(2 / 6, abs=1e-3)
    assert sum(fp["cuisine"].values()) == pytest.approx(1.0, abs=1e-3)


def test_top_cuisine_tie_breaking_is_deterministic():
    # Equal weight (3.0 each) for Pakistani Food and Desserts -> CATEGORIES order picks Pakistani Food.
    events = [ev("consumed", "gul", "2026-11-24T10:00:00Z"), ev("consumed", "bir", "2026-11-24T11:00:00Z")]
    assert derive_fingerprint(events, get_dish)["topCuisine"] == "Pakistani Food"
    assert derive_fingerprint(list(reversed(events)), get_dish)["topCuisine"] == "Pakistani Food"


def test_rejected_dishes_do_not_raise_a_cuisine_and_are_listed():
    fp = derive_fingerprint([ev("rejected", "bur"), ev("viewed", "gul")], get_dish)
    assert fp["cuisine"]["Fast Food"] == 0.0
    assert fp["rejectedDishIds"] == ["bur"]


def test_later_positive_event_clears_an_earlier_rejection():
    e1 = ev("rejected", "bur", "2026-11-24T10:00:00Z")
    e2 = ev("consumed", "bur", "2026-11-24T12:00:00Z")
    assert derive_fingerprint([e1, e2], get_dish)["rejectedDishIds"] == []
    # Out-of-order arrival still resolves chronologically.
    assert derive_fingerprint([e2, e1], get_dish)["rejectedDishIds"] == []


def test_later_rejection_overrides_earlier_positive_even_out_of_order():
    early_ok = ev("consumed", "bur", "2026-11-24T09:00:00Z")
    late_rej = ev("rejected", "bur", "2026-11-24T15:00:00Z")
    assert derive_fingerprint([early_ok, late_rej], get_dish)["rejectedDishIds"] == ["bur"]
    assert derive_fingerprint([late_rej, early_ok], get_dish)["rejectedDishIds"] == ["bur"]


def test_permutation_invariance_across_mixed_timestamps_and_offsets():
    events = [
        ev("viewed", "bir", "2026-11-24T09:00:00+05:00"),      # 04:00Z
        ev("rejected", "bur", "2026-11-24T08:00:00Z"),         # 08:00Z
        ev("consumed", "bur", "2026-11-24T14:00:00+05:00"),    # 09:00Z (after rejection)
        ev("selected", "gul", "2026-11-24T08:00:00Z"),         # same timestamp as rejection
    ]
    baseline = derive_fingerprint(events, get_dish)
    for perm in itertools.permutations(events):
        assert derive_fingerprint(perm, get_dish) == baseline


def test_equal_timestamp_tie_breaking_is_deterministic_and_conservative():
    same_ts = "2026-11-24T12:00:00Z"
    a = ev("consumed", "bur", same_ts)
    b = ev("rejected", "bur", same_ts)
    fp_ab = derive_fingerprint([a, b], get_dish)
    fp_ba = derive_fingerprint([b, a], get_dish)
    assert fp_ab == fp_ba
    assert fp_ab["rejectedDishIds"] == ["bur"]


def test_spice_level_is_weighted_and_unknown_is_not_guessed():
    fp = derive_fingerprint([ev("consumed", "bir"), ev("consumed", "kar")], get_dish)
    assert fp["spice"] == {"level": 2.5, "samples": 2}
    only_unknown = derive_fingerprint([ev("consumed", "bur")], get_dish)  # burger has no spiceLevel
    assert only_unknown["spice"] == {"level": None, "samples": 0}


@pytest.mark.parametrize("ids,expected", [(["gul"], "small"), (["kar"], "medium"), (["bir", "bur"], "large")])
def test_portion_preference_from_calories(ids, expected):
    assert derive_fingerprint([ev("consumed", i) for i in ids], get_dish)["portion"] == expected


def test_unknown_and_malformed_events_are_skipped_and_counted():
    fp = derive_fingerprint([
        None,
        "not-a-dict",
        123,
        ev("consumed", "ghost"),
        ev("teleported", "bir"),
        {"type": "viewed"},
        ev("viewed", "  bir  "),
    ], get_dish)
    assert fp["eventCount"] == 1 and fp["skippedEvents"] == 6


def test_vector_has_fixed_length_and_ranges():
    for fp in (empty_fingerprint(), derive_fingerprint([ev("consumed", "bir")], get_dish)):
        v = to_vector(fp)
        assert len(v) == VECTOR_DIM and all(0.0 <= x <= 1.0 for x in v)
    v = to_vector(derive_fingerprint([ev("consumed", "bir")], get_dish))
    assert v[CATEGORIES.index("Pakistani Food")] == 1.0 and v[3] == 1.0 and v[-1] == 1.0


# ---- validation & service ----
def test_validate_event_normalizes_dish_id_timestamp_and_key():
    clean = validate_event({
        "type": "consumed",
        "dishId": "  bir  ",
        "occurredAt": "2026-11-24T17:00:00+05:00",
        "idempotencyKey": "  key-12345678  ",
    })
    assert clean == {
        "type": "consumed",
        "dishId": "bir",
        "occurredAt": "2026-11-24T12:00:00Z",
        "idempotencyKey": "key-12345678",
    }


@pytest.mark.parametrize("bad", [
    None,
    "x",
    {},
    ev("viewed", ""),
    ev("viewed", "   "),
    ev("viewed", 123),
    ev("flew", "bir"),
    ev("viewed", "bir", at="yesterday"),
    ev("viewed", "bir", at="2026-11-24T12:00:00"),  # naive timestamp
    ev("viewed", "bir", at="2026-11-24"),           # date-only naive timestamp
    ev("viewed", "bir", at=None),
    ev("viewed", "bir", idempotencyKey=""),
    ev("viewed", "bir", idempotencyKey="   "),
    ev("viewed", "bir", idempotencyKey=123),
    ev("viewed", "bir", idempotencyKey={"k": "v"}),
    ev("viewed", "bir", idempotencyKey=["k"]),
    ev("viewed", "ghost"),
])
def test_bad_events_are_rejected_and_change_nothing(bad):
    log, store = InMemoryEventLog(), InMemoryFingerprintStore()
    with pytest.raises(EventError):
        record_event("u1", bad, log, store, get_dish)
    assert log.all("u1") == [] and store.get("u1") is None


def test_record_event_updates_the_fingerprint():
    log, store = InMemoryEventLog(), InMemoryFingerprintStore()
    assert record_event("u1", ev("viewed", "bir"), log, store, get_dish) is True
    assert get_fingerprint("u1", store)["topCuisine"] == "Pakistani Food"
    record_event("u1", ev("consumed", "gul"), log, store, get_dish)
    record_event("u1", ev("consumed", "gul"), log, store, get_dish)
    assert get_fingerprint("u1", store)["topCuisine"] == "Desserts"


def test_repeated_idempotency_key_counts_once_and_same_key_isolated_across_users():
    log, store = InMemoryEventLog(), InMemoryFingerprintStore()
    assert record_event("u1", ev("consumed", "bir", idempotencyKey="k1"), log, store, get_dish) is True
    assert record_event("u1", ev("consumed", "bir", idempotencyKey="k1"), log, store, get_dish) is False
    assert record_event("u2", ev("consumed", "gul", idempotencyKey="k1"), log, store, get_dish) is True
    assert get_fingerprint("u1", store)["eventCount"] == 1
    assert get_fingerprint("u1", store)["topCuisine"] == "Pakistani Food"
    assert get_fingerprint("u2", store)["eventCount"] == 1
    assert get_fingerprint("u2", store)["topCuisine"] == "Desserts"


def test_customers_are_kept_apart():
    log, store = InMemoryEventLog(), InMemoryFingerprintStore()
    record_event("u1", ev("consumed", "bir"), log, store, get_dish)
    assert get_fingerprint("u2", store) == empty_fingerprint()


def test_in_memory_store_delete_removes_only_target_customer():
    store = InMemoryFingerprintStore()
    fp1 = derive_fingerprint([ev("consumed", "bir")], get_dish)
    fp2 = derive_fingerprint([ev("consumed", "gul")], get_dish)
    store.put("u1", fp1)
    store.put("u2", fp2)
    store.delete("u1")
    assert store.get("u1") is None
    assert store.get("u2") == fp2
    store.delete("ghost")  # deleting an absent customer is a safe no-op
    assert store.get("u2") == fp2


def test_get_fingerprint_handles_none_and_failing_store():
    class BrokenStore:
        def get(self, user_id):
            raise RuntimeError("db unavailable")

        def put(self, user_id, fingerprint):
            raise RuntimeError("db unavailable")

        def delete(self, user_id):
            raise RuntimeError("db unavailable")

    assert get_fingerprint("u1", None) == empty_fingerprint()
    assert get_fingerprint("u1", BrokenStore()) == empty_fingerprint()


def test_recovery_after_store_put_failure_via_rebuild():
    log = InMemoryEventLog()
    backing = InMemoryFingerprintStore()
    fail_once = {"fail": True}

    class FlakyStore:
        def get(self, user_id):
            return backing.get(user_id)

        def put(self, user_id, fingerprint):
            if fail_once["fail"]:
                fail_once["fail"] = False
                raise RuntimeError("transient write failure")
            backing.put(user_id, fingerprint)

        def delete(self, user_id):
            backing.delete(user_id)

    flaky = FlakyStore()
    with pytest.raises(RuntimeError, match="transient write failure"):
        record_event("u1", ev("consumed", "bir", idempotencyKey="k-retry-1"), log, flaky, get_dish)

    # Event was persisted in the log, fingerprint not yet written.
    assert len(log.all("u1")) == 1
    assert backing.get("u1") is None

    # A duplicate record_event returns False without duplicating the event; rebuild_fingerprint repairs the store.
    assert record_event("u1", ev("consumed", "bir", idempotencyKey="k-retry-1"), log, flaky, get_dish) is False
    rebuilt = rebuild_fingerprint("u1", log, flaky, get_dish)
    assert rebuilt["topCuisine"] == "Pakistani Food"
    assert get_fingerprint("u1", backing)["topCuisine"] == "Pakistani Food"
    assert len(log.all("u1")) == 1


# ---- MongoDB Fingerprint Store (S4-KF-21, default) ----
@pytest.fixture
def mongo_db():
    return mongomock.MongoClient().zaad


@pytest.fixture
def mongo(mongo_db):
    return MongoFingerprintStore(mongo_db)


def test_mongo_roundtrip_and_customer_isolation(mongo):
    fp = derive_fingerprint([ev("consumed", "bir")], get_dish)
    assert mongo.get("u1") is None
    mongo.put("u1", fp)
    assert mongo.get("u1") == json.loads(json.dumps(fp))
    assert mongo.get("u2") is None


def test_mongo_put_replaces_not_duplicates(mongo):
    mongo.put("u1", derive_fingerprint([ev("consumed", "bir")], get_dish))
    mongo.put("u1", derive_fingerprint([ev("consumed", "gul")], get_dish))
    assert mongo.get("u1")["topCuisine"] == "Desserts"
    assert mongo._c.count_documents({}) == 1


def test_mongo_unique_user_id_index_and_delete_isolation(mongo):
    info = mongo._c.index_information()
    assert any(v.get("unique") and [k for k, _ in v["key"]] == ["user_id"] for v in info.values())
    mongo.put("u1", derive_fingerprint([ev("consumed", "bir")], get_dish))
    mongo.put("u2", derive_fingerprint([ev("consumed", "gul")], get_dish))
    mongo.delete("u1")
    assert mongo.get("u1") is None
    assert mongo.get("u2")["topCuisine"] == "Desserts"
    mongo.delete("ghost")
    assert mongo.get("u2")["topCuisine"] == "Desserts"


def test_default_store_config_dispatch_mongo_chroma_and_invalid(monkeypatch, mongo_db):
    from app import db as db_mod
    from app.config import settings
    from app.memory import store as store_mod

    monkeypatch.setattr(db_mod, "get_db", lambda: mongo_db)
    monkeypatch.setattr(settings, "memory_store", "mongo")
    s = default_store()
    assert isinstance(s, MongoFingerprintStore)
    assert "chromadb" not in sys.modules

    seen = {}
    monkeypatch.setattr(store_mod.ChromaFingerprintStore, "persistent", classmethod(lambda cls, path: seen.setdefault("path", path)))
    monkeypatch.setattr(settings, "memory_store", "chroma")
    monkeypatch.setattr(settings, "chroma_path", "/tmp/test-chroma")
    assert default_store() == "/tmp/test-chroma"
    assert seen["path"] == "/tmp/test-chroma"

    monkeypatch.setattr(settings, "memory_store", "nope")
    with pytest.raises(ValueError, match="unknown MEMORY_STORE"):
        default_store()


# ---- MongoEventLog & rebuild_fingerprint (S4-KF-22, PR #55 contract) ----
def test_mongo_event_log_mapping_chronology_id_exclusion_and_user_isolation(mongo_db, mongo):
    add_event, list_events = _make_pr55_event_store(mongo_db)
    event_log = MongoEventLog(add_event=add_event, list_events=list_events)

    # Insert late event first, early event second (with non-UTC offset), plus duplicate and second user with same key.
    assert event_log.append("u1", {
        "type": "consumed",
        "dishId": "bir",
        "occurredAt": "2026-11-25T19:00:00+05:00",  # 14:00Z
        "idempotencyKey": "key-same-0001",
    }) is True
    assert event_log.append("u1", {
        "type": "viewed",
        "dishId": "gul",
        "occurredAt": "2026-11-25T09:00:00Z",
        "idempotencyKey": "key-early-001",
    }) is True
    assert event_log.append("u1", {
        "type": "viewed",
        "dishId": "gul",
        "occurredAt": "2026-11-25T09:00:00Z",
        "idempotencyKey": "key-early-001",
    }) is False  # duplicate for u1
    assert event_log.append("u2", {
        "type": "selected",
        "dishId": "bur",
        "occurredAt": "2026-11-25T09:00:00Z",
        "idempotencyKey": "key-same-0001",  # same key allowed for u2
    }) is True

    # Verify stored MongoDB documents use PR #55 snake_case fields.
    raw_u1 = list_events("u1")
    assert [r["dish_id"] for r in raw_u1] == ["gul", "bir"]
    assert all("_id" not in r for r in raw_u1)
    assert all(isinstance(r["occurred_at"], datetime) for r in raw_u1)

    # Verify MongoEventLog.all() maps cleanly to camelCase + UTC ISO-8601.
    camel_u1 = event_log.all("u1")
    assert camel_u1 == [
        {"type": "viewed", "dishId": "gul", "occurredAt": "2026-11-25T09:00:00Z", "idempotencyKey": "key-early-001"},
        {"type": "consumed", "dishId": "bir", "occurredAt": "2026-11-25T14:00:00Z", "idempotencyKey": "key-same-0001"},
    ]
    assert event_log.all("u2") == [
        {"type": "selected", "dishId": "bur", "occurredAt": "2026-11-25T09:00:00Z", "idempotencyKey": "key-same-0001"},
    ]

    # Rebuild persists user-isolated fingerprints into MongoFingerprintStore.
    fp1 = rebuild_fingerprint("u1", event_log, mongo, get_dish)
    fp2 = rebuild_fingerprint("u2", event_log, mongo, get_dish)
    assert fp1["topCuisine"] == "Pakistani Food"
    assert fp2["topCuisine"] == "Fast Food"
    assert get_fingerprint("u1", mongo) == fp1
    assert get_fingerprint("u2", mongo) == fp2


def test_rebuild_fingerprint_skips_unknown_dishes_stored_by_events_api(mongo_db, mongo):
    add_event, list_events = _make_pr55_event_store(mongo_db)
    event_log = MongoEventLog(add_event=add_event, list_events=list_events)

    # Simulate PR #49 POST /events storing an unknown dish_id directly without menu validation.
    assert add_event("u1", "viewed", "retired-dish-99", datetime(2026, 11, 25, 8, 0, tzinfo=timezone.utc), "key-ghost-01") is True
    assert add_event("u1", "consumed", "bir", datetime(2026, 11, 25, 9, 0, tzinfo=timezone.utc), "key-valid-01") is True

    fp = rebuild_fingerprint("u1", event_log, mongo, get_dish)
    assert fp["eventCount"] == 1
    assert fp["skippedEvents"] == 1
    assert fp["topCuisine"] == "Pakistani Food"
    assert get_fingerprint("u1", mongo) == fp
