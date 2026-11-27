"""Taste fingerprint (FR-MEM-04): cuisine preference, spice level, portion preference, derived from recorded events.

Pure functions, no storage and no clock. The fingerprint only helps ranking and greetings. It never decides
allergen safety (that stays with the Guardian, FR-ALG-08) and is never sent to the LLM as an allergen source.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

FINGERPRINT_VERSION = 1
CATEGORIES = ("Pakistani Food", "Fast Food", "Desserts")  # FR-MENU-05
EVENT_TYPES = ("viewed", "selected", "rejected", "consumed")  # contract /events; FR-MEM-01 to 03

# PLACEHOLDERS: the SRS names the three dimensions but not the weights or thresholds. Review with the supervisors.
EVENT_WEIGHT = {"viewed": 1.0, "selected": 2.0, "consumed": 3.0, "rejected": -2.0}
PORTION_SMALL_BELOW_KCAL = 350
PORTION_LARGE_FROM_KCAL = 650
SPICE_MAX = 3  # dish field spiceLevel: 0 (mild) to 3 (hot). Dish records do not carry it yet: unknown stays None.

VECTOR_DIM = len(CATEGORIES) + 1 + 3  # cuisine shares, spice/SPICE_MAX, portion one-hot (small, medium, large)


def empty_fingerprint() -> dict[str, Any]:
    return {"version": FINGERPRINT_VERSION, "cuisine": {c: 0.0 for c in CATEGORIES}, "topCuisine": None,
            "spice": {"level": None, "samples": 0}, "portion": None, "rejectedDishIds": [],
            "eventCount": 0, "skippedEvents": 0}


def derive_fingerprint(events: Iterable[dict], get_dish: Callable[[str], dict | None]) -> dict[str, Any]:
    """events: dicts with type, dishId, occurredAt. get_dish(id) returns the engine dish dict or None.
    Events with an unknown type or an unknown dish are skipped and counted, never guessed."""
    fp = empty_fingerprint()
    cuisine = {c: 0.0 for c in CATEGORIES}
    spice_sum = spice_w = 0.0
    spice_n = 0
    kcal_sum = kcal_w = 0.0
    rejected: set[str] = set()
    for e in events:
        etype, dish_id = e.get("type"), e.get("dishId")
        dish = get_dish(dish_id) if isinstance(dish_id, str) else None
        if etype not in EVENT_WEIGHT or dish is None:
            fp["skippedEvents"] += 1
            continue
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
