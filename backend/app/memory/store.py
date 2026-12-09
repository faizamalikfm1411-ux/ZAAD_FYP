"""Persistent taste memory keyed to the authenticated customer (FR-MEM-05, S4-KF-21, S4-KF-22).

MongoDB (`taste_fingerprints` collection, unique `user_id` index) is the default store (`MEMORY_STORE=mongo`).
ChromaDB remains optional (`MEMORY_STORE=chroma` with `CHROMA_PATH`).
`MongoEventLog` adapts Faiza's PR #49/#55 snake_case event persistence (`stores.add_event` / `stores.list_events`)
to the memory service's camelCase `EventLog` contract."""
from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any, Protocol

from pymongo.errors import DuplicateKeyError

from .fingerprint import VECTOR_DIM, to_vector

COLLECTION = "taste_fingerprints"


class FingerprintStore(Protocol):
    def get(self, user_id: str) -> dict[str, Any] | None: ...
    def put(self, user_id: str, fingerprint: dict[str, Any]) -> None: ...
    def delete(self, user_id: str) -> None: ...


class InMemoryFingerprintStore:
    def __init__(self):
        self._d: dict[str, dict] = {}

    def get(self, user_id):
        fp = self._d.get(user_id)
        return None if fp is None else json.loads(json.dumps(fp))

    def put(self, user_id, fingerprint):
        self._d[user_id] = json.loads(json.dumps(fingerprint))

    def delete(self, user_id):
        self._d.pop(user_id, None)


class MongoFingerprintStore:
    """One document per customer in the `taste_fingerprints` collection, in the same MongoDB as the rest of the data.
    Survives restarts on hosts with an ephemeral disk (Render free). Keyed on unique `user_id` (matches PR #55 and
    PR #60 backup/restore)."""

    def __init__(self, db, collection: str = COLLECTION):
        self._c = db[collection]
        self._c.create_index("user_id", unique=True)

    def get(self, user_id: str) -> dict[str, Any] | None:
        doc = self._c.find_one({"user_id": user_id}, {"_id": 0})
        return None if doc is None else doc["fingerprint"]

    def put(self, user_id: str, fingerprint: dict[str, Any]) -> None:
        doc = {"user_id": user_id, "fingerprint": json.loads(json.dumps(fingerprint)),
               "version": int(fingerprint.get("version", 1))}
        for attempt in (1, 2):
            try:  # two writers for a new customer can race on the unique index: the second try updates
                self._c.replace_one({"user_id": user_id}, doc, upsert=True)
                return
            except DuplicateKeyError:
                if attempt == 2:
                    raise

    def delete(self, user_id: str) -> None:
        self._c.delete_one({"user_id": user_id})


class ChromaFingerprintStore:
    def __init__(self, client, collection: str = COLLECTION):
        # l2 space: a taste vector can be all zeros (no positive events yet), which cosine cannot handle
        self._c = client.get_or_create_collection(collection, metadata={"hnsw:space": "l2"})

    @classmethod
    def persistent(cls, path: str) -> "ChromaFingerprintStore":
        import chromadb
        from chromadb.config import Settings
        return cls(chromadb.PersistentClient(path=path, settings=Settings(anonymized_telemetry=False)))

    def get(self, user_id: str) -> dict[str, Any] | None:
        r = self._c.get(ids=[user_id], include=["documents"])
        docs = r.get("documents") or []
        return json.loads(docs[0]) if docs else None

    def put(self, user_id: str, fingerprint: dict[str, Any]) -> None:
        vec = to_vector(fingerprint)
        assert len(vec) == VECTOR_DIM
        self._c.upsert(ids=[user_id], embeddings=[vec], documents=[json.dumps(fingerprint, sort_keys=True)],
                       metadatas=[{"customerId": user_id, "version": int(fingerprint.get("version", 1))}])

    def delete(self, user_id: str) -> None:
        self._c.delete(ids=[user_id])


def _to_utc_datetime(raw: Any) -> datetime:
    if isinstance(raw, datetime):
        dt = raw
    elif isinstance(raw, str) and raw.strip():
        dt = datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
    else:
        raise ValueError("occurredAt must be a datetime or ISO-8601 string")
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _to_utc_iso(raw: Any) -> str:
    return _to_utc_datetime(raw).isoformat().replace("+00:00", "Z")


class MongoEventLog:
    """Adapter bridging Faiza's PR #49/#55 snake_case event persistence (`stores.add_event` / `stores.list_events`)
    to the memory service's camelCase `EventLog` protocol (S4-KF-22).

    Expected backing signatures (PR #55):
      add_event(user_id: str, event_type: str, dish_id: str, occurred_at: datetime, idempotency_key: str | None) -> bool
      list_events(user_id: str) -> list[dict]
    """

    def __init__(
        self,
        add_event: Callable[[str, str, str, datetime, str | None], bool] | None = None,
        list_events: Callable[[str], list[dict]] | None = None,
    ):
        self._add_event = add_event
        self._list_events = list_events

    def _resolve_add(self):
        if self._add_event is not None:
            return self._add_event
        from app import stores
        fn = getattr(stores, "add_event", None)
        if fn is None:
            raise RuntimeError("stores.add_event is unavailable (requires PR #49/#55)")
        return fn

    def _resolve_list(self):
        if self._list_events is not None:
            return self._list_events
        from app import stores
        fn = getattr(stores, "list_events", None)
        if fn is None:
            raise RuntimeError("stores.list_events is unavailable (requires PR #55)")
        return fn

    def append(self, user_id: str, event: dict) -> bool:
        add_fn = self._resolve_add()
        occurred_at = _to_utc_datetime(event["occurredAt"])
        return bool(add_fn(user_id, event["type"], event["dishId"], occurred_at, event.get("idempotencyKey")))

    def all(self, user_id: str) -> list[dict]:
        list_fn = self._resolve_list()
        out: list[dict] = []
        for row in list_fn(user_id):
            if not isinstance(row, dict):
                continue
            item: dict[str, Any] = {
                "type": row.get("type"),
                "dishId": row.get("dish_id"),
                "occurredAt": _to_utc_iso(row["occurred_at"]) if row.get("occurred_at") is not None else None,
            }
            if row.get("idempotency_key") is not None:
                item["idempotencyKey"] = row["idempotency_key"]
            out.append(item)
        return out


def default_store() -> FingerprintStore:
    """MEMORY_STORE=mongo (default, same database as the rest) or chroma (ChromaDB files at CHROMA_PATH, needs a
    persistent disk and `pip install -r requirements-chroma.txt`)."""
    from app.config import settings
    kind = settings.memory_store.strip().lower()
    if kind == "mongo":
        from app.db import get_db
        return MongoFingerprintStore(get_db())
    if kind == "chroma":
        return ChromaFingerprintStore.persistent(settings.chroma_path or "./chroma_data")
    raise ValueError(f"unknown MEMORY_STORE: {kind}")
