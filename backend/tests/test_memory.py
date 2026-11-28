"""Taste memory (FR-MEM-01 to 07): fingerprint derivation, persistence keyed to the customer, retrieval."""
import json
import uuid

import mongomock
import pytest

from app.memory import (EventError, MongoFingerprintStore, InMemoryFingerprintStore, derive_fingerprint, empty_fingerprint,
                        get_fingerprint, record_event, to_vector)
from app.memory.fingerprint import CATEGORIES, VECTOR_DIM
from app.memory.service import InMemoryEventLog

DISHES = {
    "bir": {"id": "bir", "category": "Pakistani Food", "calories": 650, "spiceLevel": 3},
    "kar": {"id": "kar", "category": "Pakistani Food", "calories": 550, "spiceLevel": 2},
    "bur": {"id": "bur", "category": "Fast Food", "calories": 720},
    "gul": {"id": "gul", "category": "Desserts", "calories": 300, "spiceLevel": 0},
}
get_dish = DISHES.get


def ev(t, d, at="2026-11-24T12:00:00Z", **k):
    return {"type": t, "dishId": d, "occurredAt": at, **k}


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


def test_rejected_dishes_do_not_raise_a_cuisine_and_are_listed():
    fp = derive_fingerprint([ev("rejected", "bur"), ev("viewed", "gul")], get_dish)
    assert fp["cuisine"]["Fast Food"] == 0.0
    assert fp["rejectedDishIds"] == ["bur"]


def test_later_positive_event_clears_an_earlier_rejection():
    fp = derive_fingerprint([ev("rejected", "bur"), ev("consumed", "bur")], get_dish)
    assert fp["rejectedDishIds"] == []


def test_spice_level_is_weighted_and_unknown_is_not_guessed():
    fp = derive_fingerprint([ev("consumed", "bir"), ev("consumed", "kar")], get_dish)
    assert fp["spice"] == {"level": 2.5, "samples": 2}
    only_unknown = derive_fingerprint([ev("consumed", "bur")], get_dish)  # burger has no spiceLevel
    assert only_unknown["spice"] == {"level": None, "samples": 0}


@pytest.mark.parametrize("ids,expected", [(["gul"], "small"), (["kar"], "medium"), (["bir", "bur"], "large")])
def test_portion_preference_from_calories(ids, expected):
    assert derive_fingerprint([ev("consumed", i) for i in ids], get_dish)["portion"] == expected


def test_unknown_events_and_dishes_are_skipped_and_counted():
    fp = derive_fingerprint([ev("consumed", "ghost"), ev("teleported", "bir"), {"type": "viewed"}, ev("viewed", "bir")], get_dish)
    assert fp["eventCount"] == 1 and fp["skippedEvents"] == 3


def test_vector_has_fixed_length_and_ranges():
    for fp in (empty_fingerprint(), derive_fingerprint([ev("consumed", "bir")], get_dish)):
        v = to_vector(fp)
        assert len(v) == VECTOR_DIM and all(0.0 <= x <= 1.0 for x in v)
    v = to_vector(derive_fingerprint([ev("consumed", "bir")], get_dish))
    assert v[CATEGORIES.index("Pakistani Food")] == 1.0 and v[3] == 1.0 and v[-1] == 1.0


# ---- service ----
def test_record_event_updates_the_fingerprint():
    log, store = InMemoryEventLog(), InMemoryFingerprintStore()
    assert record_event("u1", ev("viewed", "bir"), log, store, get_dish) is True
    assert get_fingerprint("u1", store)["topCuisine"] == "Pakistani Food"
    record_event("u1", ev("consumed", "gul"), log, store, get_dish)
    record_event("u1", ev("consumed", "gul"), log, store, get_dish)
    assert get_fingerprint("u1", store)["topCuisine"] == "Desserts"


def test_repeated_idempotency_key_counts_once():
    log, store = InMemoryEventLog(), InMemoryFingerprintStore()
    assert record_event("u1", ev("consumed", "bir", idempotencyKey="k1"), log, store, get_dish) is True
    assert record_event("u1", ev("consumed", "bir", idempotencyKey="k1"), log, store, get_dish) is False
    assert get_fingerprint("u1", store)["eventCount"] == 1


def test_customers_are_kept_apart():
    log, store = InMemoryEventLog(), InMemoryFingerprintStore()
    record_event("u1", ev("consumed", "bir"), log, store, get_dish)
    assert get_fingerprint("u2", store) == empty_fingerprint()


@pytest.mark.parametrize("bad", [None, "x", {}, ev("viewed", ""), ev("flew", "bir"), ev("viewed", "bir", at="yesterday"),
                                 ev("viewed", "ghost")])
def test_bad_events_are_rejected_and_change_nothing(bad):
    log, store = InMemoryEventLog(), InMemoryFingerprintStore()
    with pytest.raises(EventError):
        record_event("u1", bad, log, store, get_dish)
    assert log.all("u1") == [] and store.get("u1") is None


# ---- MongoDB store (default) ----
@pytest.fixture
def mongo():
    return MongoFingerprintStore(mongomock.MongoClient().db)


def test_mongo_roundtrip_keyed_by_customer(mongo):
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


def test_mongo_unique_index_and_delete(mongo):
    assert any(v.get("unique") for v in mongo._c.index_information().values())
    mongo.put("u1", empty_fingerprint())
    mongo.delete("u1")
    assert mongo.get("u1") is None


def test_mongo_works_with_the_event_service(mongo):
    record_event("u1", ev("consumed", "bir"), InMemoryEventLog(), mongo, get_dish)
    assert get_fingerprint("u1", mongo)["topCuisine"] == "Pakistani Food"


def test_default_store_follows_memory_store_setting(monkeypatch):
    from app.config import settings
    from app.memory import store as store_mod
    monkeypatch.setattr(settings, "memory_store", "nope")
    with pytest.raises(ValueError):
        store_mod.default_store()

