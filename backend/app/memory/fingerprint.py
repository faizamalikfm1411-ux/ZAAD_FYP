"""Taste fingerprint (FR-MEM-04): cuisine preference, spice level, portion preference, derived from recorded events.

Pure functions, no storage and no clock. The fingerprint only helps ranking and greetings. It never decides
allergen safety (that stays with the Guardian, FR-ALG-08) and is never sent to the LLM as an allergen source.
"""
from __future__ import annotations

import math
from collections.abc import Callable, Iterable
from datetime import datetime, timezone
from typing import Any

FINGERPRINT_VERSION = 1
CATEGORIES = ("Pakistani Food", "Fast Food", "Desserts")  # FR-MENU-05
EVENT_TYPES = ("viewed", "selected", "rejected", "consumed")  # contract /events; FR-MEM-01 to 03

# PLACEHOLDERS: the SRS names the three dimensions but not the weights or thresholds. Review with the supervisors.
EVENT_WEIGHT = {"viewed": 1.0, "selected": 2.0, "consumed": 3.0, "rejected": -2.0}
# Deterministic tie-break order when two events share the exact same UTC occurredAt timestamp.
# Placing "rejected" last ensures permutation invariance and conservatively preserves a same-timestamp rejection.
_EVENT_TIE_ORDER = {"viewed": 0, "selected": 1, "consumed": 2, "rejected": 3}
PORTION_SMALL_BELOW_KCAL = 350
PORTION_LARGE_FROM_KCAL = 650
SPICE_MAX = 3  # dish field spiceLevel: 0 (mild) to 3 (hot). Dish records do not carry it yet: unknown stays None.

VECTOR_DIM = len(CATEGORIES) + 1 + 3  # cuisine shares, spice/SPICE_MAX, portion one-hot (small, medium, large)
_EPOCH_UTC = datetime(1970, 1, 1, tzinfo=timezone.utc)


def empty_fingerprint() -> dict[str, Any]:
    return {"version": FINGERPRINT_VERSION, "cuisine": {c: 0.0 for c in CATEGORIES}, "topCuisine": None,
            "spice": {"level": None, "samples": 0}, "portion": None, "rejectedDishIds": [],
            "eventCount": 0, "skippedEvents": 0}


def _finite_number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    f = float(value)
    return f if math.isfinite(f) else None


def _non_negative_int(value: Any, default: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        return default
    return value if value >= 0 else default


def normalize_fingerprint(raw: Any) -> dict[str, Any]:
    """Return a canonical, deterministic copy of a taste fingerprint dict.

    Ensures all expected keys exist in fixed order, numeric values are finite and
    rounded consistently, and rejectedDishIds are deduplicated and sorted.
    Raises ValueError if raw is not a dict.
    """
    if not isinstance(raw, dict):
        raise ValueError("fingerprint must be a dict")

    raw_version = raw.get("version", FINGERPRINT_VERSION)
    version = (
        raw_version
        if (not isinstance(raw_version, bool) and isinstance(raw_version, int) and raw_version >= 1)
        else FINGERPRINT_VERSION
    )

    raw_cuisine = raw.get("cuisine") if isinstance(raw.get("cuisine"), dict) else {}
    cuisine: dict[str, float] = {}
    for cat in CATEGORIES:
        val = _finite_number(raw_cuisine.get(cat))
        cuisine[cat] = round(val, 4) if (val is not None and val >= 0.0) else 0.0

    raw_top = raw.get("topCuisine")
    top_cuisine = raw_top if raw_top in CATEGORIES else None

    raw_spice = raw.get("spice") if isinstance(raw.get("spice"), dict) else {}
    spice_val = _finite_number(raw_spice.get("level"))
    if spice_val is not None and 0.0 <= spice_val <= SPICE_MAX:
        spice_level: float | None = round(spice_val, 3)
        spice_samples = _non_negative_int(raw_spice.get("samples"), default=0)
    else:
        spice_level = None
        spice_samples = 0

    raw_portion = raw.get("portion")
    portion = raw_portion if raw_portion in ("small", "medium", "large") else None

    raw_rejected = raw.get("rejectedDishIds")
    rejected_set: set[str] = set()
    if isinstance(raw_rejected, (list, tuple, set)):
        for item in raw_rejected:
            if isinstance(item, str) and item.strip():
                rejected_set.add(item.strip())

    return {
        "version": version,
        "cuisine": cuisine,
        "topCuisine": top_cuisine,
        "spice": {"level": spice_level, "samples": spice_samples},
        "portion": portion,
        "rejectedDishIds": sorted(rejected_set),
        "eventCount": _non_negative_int(raw.get("eventCount"), default=0),
        "skippedEvents": _non_negative_int(raw.get("skippedEvents"), default=0),
    }


def _parse_utc_timestamp(raw: Any) -> datetime:
    """Normalize an ISO-8601 string or datetime to UTC for deterministic chronological sorting."""
    if isinstance(raw, datetime):
        dt = raw
    elif isinstance(raw, str) and raw.strip():
        try:
            dt = datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
        except ValueError:
            return _EPOCH_UTC
    else:
        return _EPOCH_UTC
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def derive_fingerprint(events: Iterable[dict], get_dish: Callable[[str], dict | None]) -> dict[str, Any]:
    """events: dicts with type, dishId, occurredAt. get_dish(id) returns the engine dish dict or None.
    Events are sorted chronologically in UTC (with deterministic tie-breaking) so derivation is permutation-invariant.
    Malformed items, unknown types, or unknown dishes are skipped and counted, never guessed."""
    fp = empty_fingerprint()
    cuisine = {c: 0.0 for c in CATEGORIES}
    spice_sum = spice_w = 0.0
    spice_n = 0
    kcal_sum = kcal_w = 0.0
    rejected: set[str] = set()

    valid: list[tuple[tuple[datetime, int, str, str], str, str, dict]] = []
    for e in events:
        if not isinstance(e, dict):
            fp["skippedEvents"] += 1
            continue
        etype = e.get("type")
        raw_dish_id = e.get("dishId")
        dish_id = raw_dish_id.strip() if isinstance(raw_dish_id, str) else ""
        dish = get_dish(dish_id) if dish_id else None
        if etype not in EVENT_WEIGHT or dish is None:
            fp["skippedEvents"] += 1
            continue
        ts = _parse_utc_timestamp(e.get("occurredAt"))
        key_str = e.get("idempotencyKey") if isinstance(e.get("idempotencyKey"), str) else ""
        sort_key = (ts, _EVENT_TIE_ORDER[etype], dish_id, key_str)
        valid.append((sort_key, etype, dish_id, dish))

    valid.sort(key=lambda item: item[0])

    for _, etype, dish_id, dish in valid:
        fp["eventCount"] += 1
        w = EVENT_WEIGHT[etype]
        if etype == "rejected":
            rejected.add(dish_id)
        elif dish_id in rejected:
            rejected.discard(dish_id)  # a later positive event on the same dish overrides an earlier rejection
        if w <= 0:
            continue
        cat = dish.get("category")
        if cat in cuisine:
            cuisine[cat] += w
        s = dish.get("spiceLevel")
        if isinstance(s, (int, float)) and not isinstance(s, bool) and 0 <= s <= SPICE_MAX:
            spice_sum += w * s
            spice_w += w
            spice_n += 1
        k = dish.get("calories")
        if isinstance(k, (int, float)) and not isinstance(k, bool) and k >= 0:
            kcal_sum += w * k
            kcal_w += w

    total = sum(cuisine.values())
    if total > 0:
        fp["cuisine"] = {c: round(v / total, 4) for c, v in cuisine.items()}
        fp["topCuisine"] = max(CATEGORIES, key=lambda c: (cuisine[c], -CATEGORIES.index(c)))
    if spice_w > 0:
        fp["spice"] = {"level": round(spice_sum / spice_w, 3), "samples": spice_n}
    if kcal_w > 0:
        mean = kcal_sum / kcal_w
        fp["portion"] = "small" if mean < PORTION_SMALL_BELOW_KCAL else "large" if mean >= PORTION_LARGE_FROM_KCAL else "medium"
    fp["rejectedDishIds"] = sorted(rejected)
    return fp


def to_vector(fp: dict[str, Any]) -> list[float]:
    """Fixed-length vector for the vector store: cuisine shares, spice level scaled to 0..1, portion one-hot."""
    spice = fp["spice"]["level"]
    portion = fp["portion"]
    return ([float(fp["cuisine"].get(c, 0.0)) for c in CATEGORIES]
            + [0.0 if spice is None else float(spice) / SPICE_MAX]
            + [1.0 if portion == p else 0.0 for p in ("small", "medium", "large")])
