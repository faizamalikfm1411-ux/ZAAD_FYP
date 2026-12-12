"""Persistent taste memory keyed to the authenticated customer (FR-MEM-05, S4-KF-21, S4-KF-22).

MongoDB (`taste_fingerprints` collection, unique `user_id` index) is the default store (`MEMORY_STORE=mongo`).
ChromaDB remains optional (`MEMORY_STORE=chroma` with `CHROMA_PATH`).
`MongoEventLog` adapts Faiza's PR #49/#55 snake_case event persistence (`stores.add_event` / `stores.list_events`)
to the memory service's camelCase `EventLog` contract."""
from __future__ import annotations

import json
import logging
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any, Protocol

from pymongo.errors import DuplicateKeyError

from .fingerprint import EVENT_TYPES, VECTOR_DIM, normalize_fingerprint, to_vector

COLLECTION = "taste_fingerprints"
log = logging.getLogger("zaad.memory")


def _validate_user_id(user_id: Any) -> str:
    """Ensure user_id is a non-blank string (prevents empty keys and MongoDB operator injection)."""
    if not isinstance(user_id, str) or not user_id.strip():
        raise ValueError("user_id must be a non-empty string")
    return user_id.strip()


class FingerprintStore(Protocol):
    def get(self, user_id: str) -> dict[str, Any] | None: ...
    def put(self, user_id: str, fingerprint: dict[str, Any]) -> None: ...
    def delete(self, user_id: str) -> None: ...


class InMemoryFingerprintStore:
    def __init__(self):
        self._d: dict[str, dict] = {}

    def get(self, user_id):
        uid = _validate_user_id(user_id)
        fp = self._d.get(uid)
        return None if fp is None else normalize_fingerprint(fp)

    def put(self, user_id, fingerprint):
        uid = _validate_user_id(user_id)
        self._d[uid] = normalize_fingerprint(fingerprint)

    def delete(self, user_id):
        uid = _validate_user_id(user_id)
        self._d.pop(uid, None)


class MongoFingerprintStore:
    """One document per customer in the `taste_fingerprints` collection, in the same MongoDB as the rest of the data.
    Survives restarts on hosts with an ephemeral disk (Render free). Keyed on unique `user_id` (matches PR #55 and
    PR #60 backup/restore)."""

    def __init__(self, db, collection: str = COLLECTION):
        self._c = db[collection]
        self._index_ready = False
        self._ensure_index(ignore_errors=True)

    def _ensure_index(self, *, ignore_errors: bool = False) -> None:
        if self._index_ready:
            return
        try:
            self._c.create_index("user_id", unique=True)
            self._index_ready = True
        except Exception as exc:
            if not ignore_errors:
                raise
            log.warning("taste_fingerprints index setup deferred: %s", type(exc).__name__)

    def get(self, user_id: str) -> dict[str, Any] | None:
        uid = _validate_user_id(user_id)
        doc = self._c.find_one({"user_id": uid}, {"_id": 0})
        if doc is None:
            return None
        if not isinstance(doc, dict) or doc.get("user_id") != uid:
            log.warning("taste_fingerprints document failed user ownership check")
            return None
        raw_fp = doc.get("fingerprint")
        if not isinstance(raw_fp, dict):
            log.warning("taste_fingerprints document missing valid fingerprint payload")
            return None
        return normalize_fingerprint(raw_fp)

    def put(self, user_id: str, fingerprint: dict[str, Any]) -> None:
        uid = _validate_user_id(user_id)
        clean = normalize_fingerprint(fingerprint)
        self._ensure_index(ignore_errors=False)
        doc = {
            "user_id": uid,
            "fingerprint": clean,
            "version": clean["version"],
            "updated_at": datetime.now(timezone.utc),
        }
        for attempt in (1, 2):
            try:  # two writers for a new customer can race on the unique index: the second try updates
                self._c.replace_one({"user_id": uid}, doc, upsert=True)
                return
            except DuplicateKeyError:
                if attempt == 2:
                    raise

    def delete(self, user_id: str) -> None:
        uid = _validate_user_id(user_id)
        self._c.delete_one({"user_id": uid})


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


_EPOCH_UTC = datetime(1970, 1, 1, tzinfo=timezone.utc)


def _parse_aware_utc_datetime(raw: Any) -> datetime:
    """Strictly parse a timezone-aware datetime or ISO-8601 string to UTC (for incoming event writes)."""
    if isinstance(raw, datetime):
        dt = raw
    elif isinstance(raw, str) and raw.strip():
        try:
            dt = datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
        except ValueError:
            raise ValueError("occurredAt must be a valid ISO-8601 date-time") from None
    else:
        raise ValueError("occurredAt must be a timezone-aware datetime or ISO-8601 string")
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError("occurredAt must include a timezone")
    return dt.astimezone(timezone.utc)


def _to_utc_datetime(raw: Any) -> datetime:
    """Convert a stored MongoDB timestamp (PyMongo returns naive UTC datetimes by default) to aware UTC."""
    if isinstance(raw, datetime):
        dt = raw
    elif isinstance(raw, str) and raw.strip():
        dt = datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
    else:
        raise ValueError("occurred_at must be a datetime or ISO-8601 string")
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _to_utc_iso(raw: Any) -> str | None:
    try:
        return _to_utc_datetime(raw).isoformat().replace("+00:00", "Z")
    except ValueError:
        return None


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
        uid = _validate_user_id(user_id)
        if not isinstance(event, dict):
            raise ValueError("event must be a dict")
        event_type = event.get("type")
        if event_type not in EVENT_TYPES:
            raise ValueError("unknown event type")
        raw_dish = event.get("dishId")
        if not isinstance(raw_dish, str) or not raw_dish.strip():
            raise ValueError("dishId is required")
        dish_id = raw_dish.strip()
        occurred_at = _parse_aware_utc_datetime(event.get("occurredAt"))
        raw_key = event.get("idempotencyKey")
        if raw_key is not None:
            if not isinstance(raw_key, str) or not raw_key.strip():
                raise ValueError("idempotencyKey must be a non-blank string")
            key: str | None = raw_key.strip()
        else:
            key = None
        add_fn = self._resolve_add()
        return bool(add_fn(uid, event_type, dish_id, occurred_at, key))

    def all(self, user_id: str) -> list[dict]:
        uid = _validate_user_id(user_id)
        list_fn = self._resolve_list()
        indexed: list[tuple[datetime, int, dict[str, Any]]] = []
        for idx, row in enumerate(list_fn(uid)):
            if not isinstance(row, dict):
                continue
            row_uid = row.get("user_id")
            if row_uid is not None and row_uid != uid:
                log.warning("events query returned mismatched user_id; skipping row")
                continue
            raw_at = row.get("occurred_at")
            if raw_at is not None:
                try:
                    sort_dt = _to_utc_datetime(raw_at)
                    occurred_iso: str | None = sort_dt.isoformat().replace("+00:00", "Z")
                except ValueError:
                    sort_dt = _EPOCH_UTC
                    occurred_iso = None
            else:
                sort_dt = _EPOCH_UTC
                occurred_iso = None
            item: dict[str, Any] = {
                "type": row.get("type"),
                "dishId": row.get("dish_id"),
                "occurredAt": occurred_iso,
            }
            if row.get("idempotency_key") is not None:
                item["idempotencyKey"] = row["idempotency_key"]
            indexed.append((sort_dt, idx, item))
        indexed.sort(key=lambda pair: (pair[0], pair[1]))
        return [item for _, _, item in indexed]


def default_store() -> FingerprintStore | None:
    """MEMORY_STORE=mongo (default, same database as the rest), chroma (ChromaDB files at CHROMA_PATH, needs a
    persistent disk and `pip install -r requirements-chroma.txt`), or none (disabled)."""
    from app.config import settings
    kind = settings.memory_store.strip().lower()
    if kind == "none":
        return None
    if kind == "mongo":
        from app.db import get_db
        return MongoFingerprintStore(get_db())
    if kind == "chroma":
        return ChromaFingerprintStore.persistent(settings.chroma_path or "./chroma_data")
    raise ValueError(f"unknown MEMORY_STORE: {kind}")
