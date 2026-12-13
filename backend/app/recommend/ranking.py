"""Smart Recommendation ranking (UC-06, FR-REC-01 to 09). Pure functions: no storage, no clock, no LLM.

Pipeline (SRS Figure 4.12):
1. Allergy Guardian: only dishes with verdict SAFE are candidates. DANGER is always out (FR-REC-03); CAUTION and
   UNAVAILABLE are also kept out, so a recommendation never needs a warning banner to be correct.
2. Complete and available only (FR-REC-07).
3. Calorie budget (FR-REC-02): dishes over the remaining budget are out. With no calorie goal the filter is skipped,
   never replaced by a default.
4. Optional query filters (FR-REC-08), then ranking by taste fingerprint (FR-REC-04), time of day (FR-REC-05) and
   hunger level 1 to 5 (FR-REC-06). Reasons in the customer's language (FR-REC-09).
The Guardian decides safety. Nothing here can make an unsafe dish appear: a candidate list is passed in already
checked, and the verdict function is called again here as a second gate.
"""
from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from typing import Any

# Local portion/spice thresholds (decoupled from app.memory.fingerprint while memory/ChromaDB is outside PR #2).
PORTION_SMALL_BELOW_KCAL = 350
PORTION_LARGE_FROM_KCAL = 650
SPICE_MAX = 3

# PLACEHOLDERS: the SRS names the factors but not the numbers. Review with the supervisors.
W_TASTE = 0.5
W_FIT = 0.5
NEUTRAL_TASTE = 0.5  # no history yet: taste does not move the ranking
DAYPART_SHARE = {"breakfast": 0.25, "lunch": 0.35, "dinner": 0.35, "snack": 0.15}  # of the daily calorie goal
HUNGER_FACTOR = {1: 0.6, 2: 0.8, 3: 1.0, 4: 1.2, 5: 1.4}  # scales the target meal size
LIGHT_KCAL = 400
SPICY_FROM = 2  # dish spiceLevel at or above this counts as spicy
MAX_ITEMS = 3


def daypart(hour: int) -> str:
    if not isinstance(hour, int) or isinstance(hour, bool) or not 0 <= hour <= 23:
        raise ValueError("hour must be an integer 0 to 23")
    if 5 <= hour < 11:
        return "breakfast"
    if 11 <= hour < 16:
        return "lunch"
    if 18 <= hour < 23:
        return "dinner"
    return "snack"


# Urdu word characters (letters and marks only, excluding Urdu punctuation ، ؛ ؟ ۔ which live in \u0600-\u06FF).
_UR_WORD = "\u0610-\u061A\u0620-\u065F\u066E-\u06D3\u06D5-\u06FF"
_UR_SPICY_RE = re.compile(rf"(?<![{_UR_WORD}])(?:مصالحے\s*دار|مرچ\s*دار|تیکھا|تیکھی|چٹپٹا|چٹپٹی)(?![{_UR_WORD}])")
_UR_LIGHT_RE = re.compile(rf"(?<![{_UR_WORD}])(?:ہلکا|ہلکی|کم\s*کیلوری(?:ز)?|صحت\s*بخش)(?![{_UR_WORD}])")
_UR_DESSERT_RE = re.compile(rf"(?<![{_UR_WORD}])(?:میٹھا|میٹھی|ڈیزرٹ)(?![{_UR_WORD}])")
_UR_FAST_FOOD_RE = re.compile(rf"(?<![{_UR_WORD}])(?:فاسٹ\s*فوڈ|برگر)(?![{_UR_WORD}])")
_UR_PAKISTANI_RE = re.compile(rf"(?<![{_UR_WORD}])(?:پاکستانی|دیسی)(?![{_UR_WORD}])")


def parse_query(text: str) -> dict[str, Any]:
    """Structured filters from an English, Urdu, or mixed-language request (for example 'show me something spicy' or
    'کوئی ہلکی چیز بتائیں')."""
    t = text.replace("\u200c", " ").lower()
    q: dict[str, Any] = {}
    if re.search(r"\bspic(y|ier)\b|\bhot\b|\bteekh[ai]\b|\bchatpat[ai]\b|\bmasal[ae]\s*dar\b", t) or _UR_SPICY_RE.search(t):
        q["spicy"] = True
    if re.search(r"\blight\b|low[- ]?cal|\blow calorie\b|\bhealthy\b|\bhalk[ai]\b|\bkam\s+calor(?:ie|ies)\b", t) or _UR_LIGHT_RE.search(t):
        q["light"] = True
    if re.search(r"\bdessert|\bsweet\b|\bmeeth[ai]\b", t) or _UR_DESSERT_RE.search(t):
        q["category"] = "Desserts"
    elif re.search(r"\bfast\s*food\b|\bburgers?\b", t) or _UR_FAST_FOOD_RE.search(t):
        q["category"] = "Fast Food"
    elif re.search(r"\bpakistani\b|\bdesi\b", t) or _UR_PAKISTANI_RE.search(t):
        q["category"] = "Pakistani Food"
    return q


def _num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x >= 0


def _complete(d: dict) -> bool:
    return bool(d.get("id")) and bool(d.get("nameEn") or d.get("nameUr")) and _num(d.get("calories")) \
        and bool(d.get("ingredients"))


def _taste(dish: dict, fp: dict | None) -> tuple[float, list[str]]:
    if not fp or not fp.get("eventCount"):
        return NEUTRAL_TASTE, []
    parts, codes = [], []
    share = fp.get("cuisine", {}).get(dish.get("category"), 0.0)
    parts.append(share)
    if share >= 0.4 and fp.get("topCuisine") == dish.get("category"):
        codes.append("taste_cuisine")
    lvl, s = fp.get("spice", {}).get("level"), dish.get("spiceLevel")
    if lvl is not None and _num(s) and s <= SPICE_MAX:
        parts.append(1.0 - abs(lvl - s) / SPICE_MAX)
    portion = fp.get("portion")
    if portion and _num(dish.get("calories")):
        k = dish["calories"]
        bucket = "small" if k < PORTION_SMALL_BELOW_KCAL else "large" if k >= PORTION_LARGE_FROM_KCAL else "medium"
        parts.append(1.0 if bucket == portion else 0.5)
    return sum(parts) / len(parts), codes


def _fit(dish: dict, goal: float | None, remaining: float | None, part: str, hunger: int | None) -> float:
    if goal is None or remaining is None:
        return NEUTRAL_TASTE
    target = DAYPART_SHARE[part] * goal * (HUNGER_FACTOR[hunger] if hunger else 1.0)
    target = max(1.0, min(target, remaining))
    return max(0.0, 1.0 - abs(dish["calories"] - target) / target)


def recommend(dishes: Iterable[dict], verdict: Callable[[dict], str], *, goal: float | None, remaining: float | None,
              fingerprint: dict | None, hour: int, hunger: int | None = None, query: dict | None = None,
              limit: int = MAX_ITEMS) -> dict[str, Any]:
    """Returns {"status": "OK" | "NO_MATCH", "items": [{dishId, score, reasonCodes, params}]}.
    verdict(dish) is the Guardian verdict for this customer: SAFE, CAUTION, DANGER or UNAVAILABLE."""
    if hunger is not None and (isinstance(hunger, bool) or hunger not in HUNGER_FACTOR):
        raise ValueError("hunger must be an integer 1 to 5")
    part = daypart(hour)
    q = query or {}
    rejected = set((fingerprint or {}).get("rejectedDishIds", []))
    scored = []
    for d in dishes:
        if verdict(d) != "SAFE" or not _complete(d) or d["id"] in rejected:
            continue
        if remaining is not None and d["calories"] > remaining:
            continue
        if q.get("light") and d["calories"] > LIGHT_KCAL:
            continue
        if q.get("category") and d.get("category") != q["category"]:
            continue
        if q.get("spicy") and not (_num(d.get("spiceLevel")) and d["spiceLevel"] >= SPICY_FROM):
            continue  # unknown spice is never guessed
        taste, codes = _taste(d, fingerprint)
        fit = _fit(d, goal, remaining, part, hunger)
        codes = list(codes)
        if goal is not None and fit >= 0.6:
            codes.insert(0, "fits_budget")
        if hunger and goal is not None and fit >= 0.6:
            codes.append("suits_hunger")
        scored.append({"dishId": d["id"], "score": round(W_TASTE * taste + W_FIT * fit, 4), "reasonCodes": codes,
                       "params": {"kcal": round(d["calories"]), "cuisine": d.get("category"), "daypart": part}})
    scored.sort(key=lambda x: (-x["score"], x["dishId"]))
    items = scored[:limit]
    return {"status": "OK" if items else "NO_MATCH", "items": items}


# ---- wording (FR-REC-09). Urdu is a draft: a native speaker must check it. Never says "safe". ----
CUISINE_UR = {"Pakistani Food": "پاکستانی کھانا", "Fast Food": "فاسٹ فوڈ", "Desserts": "میٹھا"}
REASON = {
    "en": {
        "fits_budget": "{kcal} kcal, fits your remaining budget.",
        "taste_cuisine": "You often choose {cuisine}.",
        "suits_hunger": "A good size for how hungry you are.",
        "default": "{kcal} kcal. A match for your profile in the available data.",
    },
    "ur": {
        "fits_budget": "{kcal} کیلوریز، آپ کی باقی ماندہ خوراک میں فٹ ہے۔",
        "taste_cuisine": "آپ اکثر {cuisine} پسند کرتے ہیں۔",
        "suits_hunger": "آپ کی بھوک کے لحاظ سے مناسب مقدار۔",
        "default": "{kcal} کیلوریز۔ دستیاب ڈیٹا میں آپ کے پروفائل سے مطابقت رکھتی ہے۔",
    },
}
NO_MATCH = {
    "en": "Your current restrictions leave no dishes to suggest. Try widening your calorie goal or diet type, or ask restaurant staff.",
    "ur": "آپ کی موجودہ پابندیوں کے ساتھ کوئی ڈش تجویز نہیں ہو سکی۔ کیلوری کا ہدف یا ڈائٹ کی قسم بدل کر دیکھیں، یا ریستوران کے عملے سے پوچھ لیں۔",
}


def reasons_text(item: dict, language: str) -> list[str]:
    if language not in REASON:
        raise ValueError("language must be en or ur")
    p = dict(item["params"])
    if language == "ur":
        p["cuisine"] = CUISINE_UR.get(p.get("cuisine"), p.get("cuisine") or "")
    codes = item["reasonCodes"] or ["default"]
    return [REASON[language][c].format(**p) for c in codes[:2]]


def with_text(result: dict, language: str) -> dict:
    """Adds customer-language reasons to each item, and the broaden-your-goals message for NO_MATCH (UC-06 E1)."""
    items = [{**i, "reasons": reasons_text(i, language)} for i in result["items"]]
    out = {"status": result["status"], "items": items}
    if result["status"] == "NO_MATCH":
        out["message"] = NO_MATCH[language]
    return out


__all__ = ["daypart", "parse_query", "recommend", "reasons_text", "with_text"]
