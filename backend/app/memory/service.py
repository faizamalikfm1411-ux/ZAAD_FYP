"""Record events and keep the fingerprint current (FR-MEM-01 to 06).

The event log store is Faiza's module (POST /events, plan 6.3: Faiza stores, Khansa uses). This service takes any
EventLog with append and all, so it works with MongoEventLog or the in-memory one below."""
from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any, Protocol

from .fingerprint import EVENT_TYPES, derive_fingerprint, empty_fingerprint, normalize_fingerprint
from .store import FingerprintStore, _validate_user_id

log = logging.getLogger("zaad.memory")


class EventLog(Protocol):
    def append(self, user_id: str, event: dict) -> bool: ...  # False if the same idempotency key was already stored
    def all(self, user_id: str) -> list[dict]: ...


class InMemoryEventLog:
    def __init__(self):
        self._events: dict[str, list[dict]] = {}
        self._keys: dict[str, set[str]] = {}

    def append(self, user_id, event):
        uid = _validate_user_id(user_id)
        key = event.get("idempotencyKey")
        if key is not None:
            if key in self._keys.setdefault(uid, set()):
                return False
            self._keys[uid].add(key)
        self._events.setdefault(uid, []).append(dict(event))
        return True

    def all(self, user_id):
        uid = _validate_user_id(user_id)
        return [dict(e) for e in self._events.get(uid, [])]


class EventError(ValueError):
    pass


def _normalize_utc_iso(raw: Any) -> str:
    """Validate and normalize a timezone-aware ISO-8601 timestamp (str or datetime) to UTC ISO-8601 ('...Z')."""
    if isinstance(raw, datetime):
        dt = raw
    elif isinstance(raw, str) and raw.strip():
        try:
            dt = datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
        except ValueError:
            raise EventError("occurredAt must be an ISO-8601 date-time") from None
    else:
        raise EventError("occurredAt must be an ISO-8601 date-time")
    if dt.tzinfo is None:
        raise EventError("occurredAt must include a timezone")
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def validate_event(event: Any) -> dict:
    if not isinstance(event, dict):
        raise EventError("event must be an object")
    if event.get("type") not in EVENT_TYPES:
        raise EventError("unknown event type")
    raw_dish = event.get("dishId")
    if not isinstance(raw_dish, str) or not raw_dish.strip():
        raise EventError("dishId is required")
    dish_id = raw_dish.strip()
    occurred_at = _normalize_utc_iso(event.get("occurredAt"))
    out = {"type": event["type"], "dishId": dish_id, "occurredAt": occurred_at}
    if "idempotencyKey" in event and event["idempotencyKey"] is not None:
        raw_key = event["idempotencyKey"]
        if not isinstance(raw_key, str) or not raw_key.strip():
            raise EventError("idempotencyKey must be a non-blank string")
        out["idempotencyKey"] = raw_key.strip()
    return out


def _require_user_id(user_id: Any) -> str:
    try:
        return _validate_user_id(user_id)
    except ValueError as exc:
        raise EventError(str(exc)) from None


def rebuild_fingerprint(user_id: str, log_store: EventLog, store: FingerprintStore | None,
                        get_dish: Callable[[str], dict | None]) -> dict:
    """Rebuild and persist a customer's fingerprint from all stored events (S4-KF-22).
    Unknown dishes in stored events are skipped and counted in skippedEvents rather than failing the rebuild.
    Safe to call again after a transient store.put() failure without losing already-recorded events."""
    uid = _require_user_id(user_id)
    fp = derive_fingerprint(log_store.all(uid), get_dish)
    if store is not None:
        store.put(uid, fp)
    return fp


def record_event(user_id: str, event: Any, event_log: EventLog, store: FingerprintStore | None,
                 get_dish: Callable[[str], dict | None]) -> bool:
    """Append the event, then rebuild and save the fingerprint from the whole log. False for a repeated key."""
    uid = _require_user_id(user_id)
    ev = validate_event(event)
    if get_dish(ev["dishId"]) is None:
        raise EventError("unknown dish")
    if not event_log.append(uid, ev):
        return False
    rebuild_fingerprint(uid, event_log, store, get_dish)
    return True


def get_fingerprint(user_id: str, store: FingerprintStore | None) -> dict:
    """For Smart Recommendation and the ARIA greeting (FR-MEM-06). A customer with no history (or an unavailable
    store) gets an empty fingerprint rather than failing."""
    if store is None or not isinstance(user_id, str) or not user_id.strip():
        return empty_fingerprint()
    try:
        raw = store.get(user_id.strip())
        if raw is None:
            return empty_fingerprint()
        return normalize_fingerprint(raw)
    except Exception as exc:
        log.warning("fingerprint store read failed: %s", type(exc).__name__)
        return empty_fingerprint()
