"""Taste memory (FR-MEM-01 to 07): fingerprint derivation, persistence keyed to the customer, retrieval."""
import json
import uuid

import pytest

from app.api import deps
from app.memory import (ChromaFingerprintStore, EventError, InMemoryFingerprintStore, derive_fingerprint, empty_fingerprint,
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


def test_get_fingerprint_store_returns_none_when_persistent_init_fails(monkeypatch):
    import app.memory.store as mem_store

    def boom():
        raise RuntimeError("persistent store unavailable")

    deps._memory_store.cache_clear()
    monkeypatch.setattr(mem_store, "default_store", boom)
    try:
        assert deps.get_fingerprint_store() is None
    finally:
        deps._memory_store.cache_clear()


# ---- ChromaDB store ----
@pytest.fixture
def chroma():
    chromadb = pytest.importorskip("chromadb")
    return ChromaFingerprintStore(chromadb.EphemeralClient(), collection=f"t_{uuid.uuid4().hex[:8]}")


def test_chroma_roundtrip_keyed_by_customer(chroma):
    fp = derive_fingerprint([ev("consumed", "bir")], get_dish)
    assert chroma.get("u1") is None
    chroma.put("u1", fp)
    assert chroma.get("u1") == json.loads(json.dumps(fp))
    assert chroma.get("u2") is None


def test_chroma_put_replaces_not_duplicates(chroma):
    chroma.put("u1", derive_fingerprint([ev("consumed", "bir")], get_dish))
    chroma.put("u1", derive_fingerprint([ev("consumed", "gul")], get_dish))
    assert chroma.get("u1")["topCuisine"] == "Desserts"
    assert chroma._c.count() == 1


def test_chroma_accepts_an_all_zero_vector(chroma):
    chroma.put("u1", empty_fingerprint())
    assert chroma.get("u1") == empty_fingerprint()


def test_chroma_delete(chroma):
    chroma.put("u1", empty_fingerprint())
    chroma.delete("u1")
    assert chroma.get("u1") is None


def test_fingerprint_survives_a_new_session(tmp_path):
    pytest.importorskip("chromadb")
    path = str(tmp_path / "chroma")
    a = ChromaFingerprintStore.persistent(path)
    record_event("u1", ev("consumed", "bir"), InMemoryEventLog(), a, get_dish)
    b = ChromaFingerprintStore.persistent(path)  # a fresh store object, as after a restart (FR-MEM-05)
    assert get_fingerprint("u1", b)["topCuisine"] == "Pakistani Food"
