"""Taste memory (FR-MEM-01 to 07, S4-KF-21, S4-KF-22): fingerprint derivation, MongoDB persistence,
MongoEventLog snake_case<->camelCase adapter, rebuild hook, and storage-neutral edge cases."""
import itertools
import json
import sys
import uuid
from datetime import datetime, timezone

import mongomock
import pytest
from pymongo.errors import AutoReconnect, DuplicateKeyError, PyMongoError, ServerSelectionTimeoutError

from app.api import deps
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
    normalize_fingerprint,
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

    monkeypatch.setattr(settings, "memory_store", "none")
    assert default_store() is None

    monkeypatch.setattr(settings, "memory_store", "nope")
    with pytest.raises(ValueError, match="unknown MEMORY_STORE"):
        default_store()


def test_mongo_persists_across_store_instances_with_updated_at_and_copy_isolation(mongo_db):
    store_a = MongoFingerprintStore(mongo_db)
    fp = derive_fingerprint([ev("consumed", "bir"), ev("rejected", "bur")], get_dish)
    store_a.put("u1", fp)

    # Mutating caller's dict after put does not affect stored record.
    fp["rejectedDishIds"].append("gul")
    fp["topCuisine"] = "Desserts"

    # Fresh store instance (simulating process restart) reads back persisted data.
    store_b = MongoFingerprintStore(mongo_db)
    loaded = store_b.get("u1")
    assert loaded == derive_fingerprint([ev("consumed", "bir"), ev("rejected", "bur")], get_dish)

    # Mutating returned dict does not affect subsequent reads.
    loaded["rejectedDishIds"].append("kar")
    assert store_b.get("u1")["rejectedDishIds"] == ["bur"]

    # Backing MongoDB document records user_id, version, and UTC updated_at.
    raw_doc = mongo_db["taste_fingerprints"].find_one({"user_id": "u1"}, {"_id": 0})
    assert raw_doc["user_id"] == "u1"
    assert raw_doc["version"] == 1
    assert isinstance(raw_doc["updated_at"], datetime)


def test_mongo_put_duplicate_key_race_retries_once_then_raises(mongo_db, monkeypatch):
    store = MongoFingerprintStore(mongo_db)
    fp = derive_fingerprint([ev("consumed", "bir")], get_dish)
    real_replace = store._c.replace_one
    calls = {"n": 0}

    def flaky_once(*args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            raise DuplicateKeyError("simulated upsert race")
        return real_replace(*args, **kwargs)

    monkeypatch.setattr(store._c, "replace_one", flaky_once)
    store.put("u1", fp)
    assert calls["n"] == 2
    assert store.get("u1") == fp

    def always_collide(*args, **kwargs):
        raise DuplicateKeyError("persistent collision")

    monkeypatch.setattr(store._c, "replace_one", always_collide)
    with pytest.raises(DuplicateKeyError):
        store.put("u1", fp)


def test_fingerprint_normalization_is_deterministic_on_put_and_get(mongo_db):
    store = MongoFingerprintStore(mongo_db)
    messy = {
        "version": 1,
        "cuisine": {
            "Desserts": 0.3333333,
            "Pakistani Food": 0.6666666,
            "Unknown": 0.9,
        },
        "topCuisine": "Pakistani Food",
        "spice": {"level": 2.3456, "samples": 3},
        "portion": "medium",
        "rejectedDishIds": ["  bur ", "bir", "bur", "", 123],
        "eventCount": 4,
        "skippedEvents": 1,
        "extraNoise": "ignored",
    }
    expected = {
        "version": 1,
        "cuisine": {"Pakistani Food": 0.6667, "Fast Food": 0.0, "Desserts": 0.3333},
        "topCuisine": "Pakistani Food",
        "spice": {"level": 2.346, "samples": 3},
        "portion": "medium",
        "rejectedDishIds": ["bir", "bur"],
        "eventCount": 4,
        "skippedEvents": 1,
    }
    store.put("u1", messy)
    loaded = store.get("u1")
    assert loaded == expected
    assert list(loaded.keys()) == list(empty_fingerprint().keys())
    assert list(loaded["cuisine"].keys()) == list(CATEGORIES)

    # Invalid/non-finite fields normalize safely to canonical defaults.
    sanitized = normalize_fingerprint({
        "version": True,
        "cuisine": {"Pakistani Food": float("nan"), "Fast Food": -5.0, "Desserts": True},
        "topCuisine": "Mars Food",
        "spice": {"level": 99, "samples": -2},
        "portion": "huge",
        "rejectedDishIds": "not-a-list",
        "eventCount": -3,
        "skippedEvents": True,
    })
    assert sanitized == empty_fingerprint()

    with pytest.raises(ValueError, match="fingerprint must be a dict"):
        store.put("u1", "not-a-dict")  # type: ignore[arg-type]


def test_mongo_corrupt_stored_document_returns_none_and_safe_empty_fallback(mongo_db):
    store = MongoFingerprintStore(mongo_db)
    mongo_db["taste_fingerprints"].insert_one({"user_id": "u-missing-fp", "version": 1})
    mongo_db["taste_fingerprints"].insert_one({"user_id": "u-bad-fp", "fingerprint": "corrupt"})

    assert store.get("u-missing-fp") is None
    assert store.get("u-bad-fp") is None
    assert get_fingerprint("u-missing-fp", store) == empty_fingerprint()
    assert get_fingerprint("u-bad-fp", store) == empty_fingerprint()


@pytest.mark.parametrize("bad_uid", ["", "   ", None, 123, {"$ne": ""}, {"$gt": ""}])
def test_user_id_validation_blocks_blank_and_nosql_injection(mongo, bad_uid):
    fp_a = derive_fingerprint([ev("consumed", "bir")], get_dish)
    mongo.put("u-victim", fp_a)

    with pytest.raises(ValueError, match="user_id"):
        mongo.get(bad_uid)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="user_id"):
        mongo.put(bad_uid, fp_a)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="user_id"):
        mongo.delete(bad_uid)  # type: ignore[arg-type]

    # get_fingerprint degrades safely to empty without leaking victim's fingerprint.
    assert get_fingerprint(bad_uid, mongo) == empty_fingerprint()  # type: ignore[arg-type]
    assert mongo.get("u-victim") == fp_a


def test_mongo_get_refuses_mismatched_user_document(mongo_db, monkeypatch):
    store = MongoFingerprintStore(mongo_db)
    fp_victim = derive_fingerprint([ev("consumed", "bir")], get_dish)
    store.put("u-victim", fp_victim)

    # Simulate a misrouted DB response returning another user's document.
    monkeypatch.setattr(
        store._c,
        "find_one",
        lambda *_args, **_kwargs: {"user_id": "u-victim", "fingerprint": fp_victim},
    )
    assert store.get("u-other") is None
    assert get_fingerprint("u-other", store) == empty_fingerprint()


def test_mongo_store_handles_deferred_index_and_read_failures_gracefully(mongo_db, monkeypatch):
    class FlakyIndexCollection:
        def __init__(self, inner):
            self._inner = inner
            self.index_attempts = 0
            self.fail_index = True

        def create_index(self, *args, **kwargs):
            self.index_attempts += 1
            if self.fail_index:
                raise ServerSelectionTimeoutError("mongo unreachable at startup")
            return self._inner.create_index(*args, **kwargs)

        def __getattr__(self, name):
            return getattr(self._inner, name)

    wrapped_coll = FlakyIndexCollection(mongo_db["taste_fingerprints"])
    fake_db = {"taste_fingerprints": wrapped_coll}

    # Construction does not crash when MongoDB is temporarily unreachable.
    store = MongoFingerprintStore(fake_db)
    assert wrapped_coll.index_attempts == 1
    assert store._index_ready is False

    # Once MongoDB recovers, put() creates the unique index and persists cleanly.
    wrapped_coll.fail_index = False
    fp = derive_fingerprint([ev("consumed", "gul")], get_dish)
    store.put("u1", fp)
    assert wrapped_coll.index_attempts == 2
    assert store._index_ready is True
    assert store.get("u1") == fp

    # Transient read failure during ARIA lookup returns empty_fingerprint without crashing.
    def fail_find(*_args, **_kwargs):
        raise AutoReconnect("connection dropped")

    monkeypatch.setattr(mongo_db["taste_fingerprints"], "find_one", fail_find)
    with pytest.raises(PyMongoError):
        store.get("u1")
    assert get_fingerprint("u1", store) == empty_fingerprint()


def test_deps_get_fingerprint_store_uses_mongo_when_configured_and_degrades_gracefully(monkeypatch, mongo_db):
    from app import db as db_mod
    from app.config import settings

    # Configured MongoDB -> returns MongoFingerprintStore.
    monkeypatch.setattr(db_mod, "get_db", lambda: mongo_db)
    monkeypatch.setattr(settings, "memory_store", "mongo")
    monkeypatch.setattr(settings, "mongodb_uri", "mongodb://example.invalid:27017/zaad")
    store = deps.get_fingerprint_store()
    assert isinstance(store, MongoFingerprintStore)

    # Unconfigured MONGODB_URI -> returns None without attempting DB connection.
    def should_not_connect():
        raise AssertionError("get_db should not be called when MONGODB_URI is empty")

    monkeypatch.setattr(db_mod, "get_db", should_not_connect)
    monkeypatch.setattr(settings, "mongodb_uri", "")
    assert deps.get_fingerprint_store() is None

    # Explicitly disabled -> returns None.
    monkeypatch.setattr(settings, "memory_store", "none")
    monkeypatch.setattr(settings, "mongodb_uri", "mongodb://example.invalid:27017/zaad")
    assert deps.get_fingerprint_store() is None

    # Unavailable MongoDB or invalid config -> logs warning and returns None instead of crashing.
    def broken_db():
        raise ServerSelectionTimeoutError("atlas down")

    monkeypatch.setattr(db_mod, "get_db", broken_db)
    monkeypatch.setattr(settings, "memory_store", "mongo")
    assert deps.get_fingerprint_store() is None

    monkeypatch.setattr(settings, "memory_store", "invalid-backend")
    assert deps.get_fingerprint_store() is None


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


@pytest.mark.parametrize("bad_event", [
    None,
    "not-a-dict",
    {"type": "teleported", "dishId": "bir", "occurredAt": "2026-11-25T12:00:00Z"},
    {"type": "viewed", "dishId": "   ", "occurredAt": "2026-11-25T12:00:00Z"},
    {"type": "viewed", "dishId": "bir", "occurredAt": "2026-11-25T12:00:00"},  # timezone-naive ISO string
    {"type": "viewed", "dishId": "bir", "occurredAt": datetime(2026, 11, 25, 12, 0)},  # timezone-naive datetime
    {"type": "viewed", "dishId": "bir", "occurredAt": "not-a-timestamp"},
    {"type": "viewed", "dishId": "bir", "occurredAt": None},
    {"type": "viewed", "dishId": "bir", "occurredAt": "2026-11-25T12:00:00Z", "idempotencyKey": "   "},
    {"type": "viewed", "dishId": "bir", "occurredAt": "2026-11-25T12:00:00Z", "idempotencyKey": 42},
])
def test_mongo_event_log_append_rejects_invalid_and_naive_timestamps_without_calling_db(bad_event):
    called = {"n": 0}

    def add_event(*_args):
        called["n"] += 1
        return True

    event_log = MongoEventLog(add_event=add_event, list_events=lambda _u: [])
    with pytest.raises(ValueError):
        event_log.append("u1", bad_event)  # type: ignore[arg-type]
    assert called["n"] == 0


def test_mongo_event_log_all_enforces_chronological_order_and_skips_mismatched_user():
    # Simulate unsorted rows (including PyMongo naive UTC datetime and a leaked cross-user row).
    rows = [
        {
            "user_id": "u1",
            "type": "consumed",
            "dish_id": "bir",
            "occurred_at": "2026-11-25T19:00:00+05:00",  # 14:00Z (latest)
            "idempotency_key": "k-late",
        },
        {
            "user_id": "u2",  # cross-user leak must be dropped
            "type": "consumed",
            "dish_id": "bur",
            "occurred_at": datetime(2026, 11, 25, 10, 0),
            "idempotency_key": "k-other",
        },
        {
            "user_id": "u1",
            "type": "viewed",
            "dish_id": "gul",
            "occurred_at": datetime(2026, 11, 25, 9, 0),  # naive UTC as returned by PyMongo (earliest)
            "idempotency_key": "k-early",
        },
        {
            "user_id": "u1",
            "type": "selected",
            "dish_id": "kar",
            "occurred_at": datetime(2026, 11, 25, 11, 0, tzinfo=timezone.utc),  # middle
        },
    ]
    event_log = MongoEventLog(add_event=lambda *_a: True, list_events=lambda _u: rows)
    result = event_log.all("u1")
    assert result == [
        {"type": "viewed", "dishId": "gul", "occurredAt": "2026-11-25T09:00:00Z", "idempotencyKey": "k-early"},
        {"type": "selected", "dishId": "kar", "occurredAt": "2026-11-25T11:00:00Z"},
        {"type": "consumed", "dishId": "bir", "occurredAt": "2026-11-25T14:00:00Z", "idempotencyKey": "k-late"},
    ]


def test_mongo_event_log_unavailable_stores_raises_clear_runtime_error(monkeypatch):
    from app import stores
    monkeypatch.delattr(stores, "add_event", raising=False)
    monkeypatch.delattr(stores, "list_events", raising=False)
    event_log = MongoEventLog()
    with pytest.raises(RuntimeError, match="stores.add_event"):
        event_log.append("u1", ev("viewed", "bir"))
    with pytest.raises(RuntimeError, match="stores.list_events"):
        event_log.all("u1")


def test_record_event_rebuilds_only_on_new_events_and_skips_duplicates_and_rejections(mongo_db, mongo, monkeypatch):
    add_event, list_events = _make_pr55_event_store(mongo_db)
    event_log = MongoEventLog(add_event=add_event, list_events=list_events)

    put_calls = {"n": 0}
    real_put = mongo.put

    def tracked_put(user_id, fp):
        put_calls["n"] += 1
        real_put(user_id, fp)

    monkeypatch.setattr(mongo, "put", tracked_put)

    # 1. Accepted event -> persists event and rebuilds fingerprint (put_calls == 1).
    assert record_event("u1", ev("consumed", "bir", idempotencyKey="k-1"), event_log, mongo, get_dish) is True
    assert put_calls["n"] == 1
    assert get_fingerprint("u1", mongo)["topCuisine"] == "Pakistani Food"
    assert get_fingerprint("u1", mongo)["eventCount"] == 1

    # 2. Duplicate idempotency key -> returns False and does NOT rebuild fingerprint.
    assert record_event("u1", ev("consumed", "bir", idempotencyKey="k-1"), event_log, mongo, get_dish) is False
    assert put_calls["n"] == 1
    assert get_fingerprint("u1", mongo)["eventCount"] == 1

    # 3. Rejected/invalid events (naive timestamp, unknown dish, invalid user_id) -> raise EventError, NO rebuild.
    with pytest.raises(EventError):
        record_event("u1", ev("consumed", "bir", at="2026-11-25T12:00:00"), event_log, mongo, get_dish)
    with pytest.raises(EventError):
        record_event("u1", ev("consumed", "ghost-dish"), event_log, mongo, get_dish)
    with pytest.raises(EventError):
        record_event({"$ne": ""}, ev("consumed", "bir"), event_log, mongo, get_dish)  # type: ignore[arg-type]
    with pytest.raises(EventError):
        rebuild_fingerprint("   ", event_log, mongo, get_dish)
    assert put_calls["n"] == 1

    # 4. Second user with same idempotency key -> isolated event log and isolated fingerprint.
    assert record_event("u2", ev("consumed", "gul", idempotencyKey="k-1"), event_log, mongo, get_dish) is True
    assert put_calls["n"] == 2
    assert get_fingerprint("u1", mongo)["topCuisine"] == "Pakistani Food"
    assert get_fingerprint("u2", mongo)["topCuisine"] == "Desserts"
    assert get_fingerprint("u1", mongo)["eventCount"] == 1
    assert get_fingerprint("u2", mongo)["eventCount"] == 1


def test_record_event_propagates_mongo_failures_without_reporting_success(mongo_db, mongo, monkeypatch):
    add_event, list_events = _make_pr55_event_store(mongo_db)
    event_log = MongoEventLog(add_event=add_event, list_events=list_events)

    # Case 1: MongoDB failure during event insert -> raises PyMongoError, no fingerprint write.
    put_calls = {"n": 0}
    real_put = mongo.put

    def tracked_put(user_id, fp):
        put_calls["n"] += 1
        real_put(user_id, fp)

    monkeypatch.setattr(mongo, "put", tracked_put)

    def failing_add(*_args):
        raise AutoReconnect("events collection unreachable")

    broken_add_log = MongoEventLog(add_event=failing_add, list_events=list_events)
    with pytest.raises(PyMongoError):
        record_event("u1", ev("consumed", "bir", idempotencyKey="k-fail-1"), broken_add_log, mongo, get_dish)
    assert put_calls["n"] == 0
    assert mongo.get("u1") is None

    # Case 2: Event persists, then MongoDB fails during fingerprint put -> raises PyMongoError (never reports True),
    # and subsequent rebuild_fingerprint recovers cleanly without duplicating the event.
    def failing_put_once(user_id, fp):
        raise ServerSelectionTimeoutError("taste_fingerprints write timed out")

    monkeypatch.setattr(mongo, "put", failing_put_once)
    with pytest.raises(PyMongoError):
        record_event("u1", ev("consumed", "gul", idempotencyKey="k-fail-2"), event_log, mongo, get_dish)
    assert len(event_log.all("u1")) == 1
    assert mongo.get("u1") is None

    # Restore put and verify idempotent rebuild recovers full state.
    monkeypatch.setattr(mongo, "put", real_put)
    rebuilt = rebuild_fingerprint("u1", event_log, mongo, get_dish)
    assert rebuilt["topCuisine"] == "Desserts"
    assert rebuilt["eventCount"] == 1
    assert get_fingerprint("u1", mongo) == rebuilt
