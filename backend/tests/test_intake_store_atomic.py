"""S2-FM-12: confirm and undo are atomic and idempotent in the MongoDB store (FR-HLT-06).

Runs against mongomock, so no database is needed. The same assertions hold for a real MongoDB because
add and remove are single conditional update operations.
"""
from concurrent.futures import ThreadPoolExecutor

import mongomock
import pytest

from api import deps
from app import stores

U, DAY = "u1", "2026-11-23"


def _entry(key, kcal=650):
    return {"confirmationId": key, "dishId": "d1", "calories": kcal}


@pytest.fixture
def store(monkeypatch):
    db = mongomock.MongoClient().db
    monkeypatch.setattr(stores, "get_db", lambda: db)
    stores.ensure_indexes()
    return deps.MongoIntakeStore()


def test_add_first_entry_then_duplicate(store):
    assert store.add(U, DAY, _entry("k1")) is True
    assert store.add(U, DAY, _entry("k1")) is False
    assert [e["confirmationId"] for e in store.consumed(U, DAY)] == ["k1"]


def test_two_different_keys_both_count(store):
    assert store.add(U, DAY, _entry("k1")) and store.add(U, DAY, _entry("k2"))
    assert len(store.consumed(U, DAY)) == 2


def test_remove_is_idempotent(store):
    store.add(U, DAY, _entry("k1"))
    assert store.remove(U, DAY, "k1") is True
    assert store.remove(U, DAY, "k1") is False
    assert store.consumed(U, DAY) == []


def test_users_and_days_are_separate(store):
    store.add(U, DAY, _entry("k1"))
    assert store.add("u2", DAY, _entry("k1")) is True
    assert store.add(U, "2026-11-24", _entry("k1")) is True


def test_unique_index_exists(store):
    names = store._coll().index_information()
    assert any(
        v.get("unique") and [k for k, _ in v["key"]] == ["user_id", "day"]
        for v in names.values()
    )


def test_same_key_twenty_times_in_parallel_counts_once(store):
    with ThreadPoolExecutor(max_workers=20) as ex:
        results = list(ex.map(lambda _: store.add(U, DAY, _entry("same")), range(20)))
    assert results.count(True) == 1
    assert len(store.consumed(U, DAY)) == 1
