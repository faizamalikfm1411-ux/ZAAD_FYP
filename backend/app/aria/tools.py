"""Tools the ARIA agent may call (plan Week 13: search dishes, check allergy, hunger level; FR-REC, FR-ALG-08).

Design rules, in order of importance:
1. The Guardian is code, not a tool the model can choose to skip. Every tool that returns dishes returns only dishes
   whose verdict for this customer is SAFE, and `dish_cards` checks the verdict again before anything is shown. The
   model cannot put a blocked dish in front of the customer, whatever it says or is told.
2. `check_allergy` exists so the model can answer "is X OK for me?" from a real verdict. It returns only the verdict
   (SAFE, CAUTION, DANGER, UNAVAILABLE): no allergen ids, matched ingredients or profile data go to the LLM provider.
   An unknown dish is UNAVAILABLE, never SAFE.
3. Arguments are validated strictly. A bad call returns {"error": ...} for the model to correct; nothing raises.
4. Tool results never contain instructions the model should follow: only ids, names, calories and codes.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.api.allergy import guardian_result
from app.health import IntakeError, evaluate_dish_budget, new_session
from app.recommend import reasons_text, recommend

from . import templates as T

log = logging.getLogger("zaad.aria.tools")

CATEGORIES = ("Pakistani Food", "Fast Food", "Desserts")
MAX_CARDS = 3
_APOSTROPHE_RE = re.compile(r"[\u2018\u2019\u02bc]")


@dataclass
class ToolContext:
    dishes: list[dict]
    engine_profile: dict | None
    session_src: dict | None  # dailyCalorieGoal, dietType, consumed
    rules: dict
    now: datetime
    hour: int
    fingerprint: dict | None = None
    language: str = "en"
    query: dict | None = None
    hunger: int | None = None
    offered: list[str] = field(default_factory=list)  # SAFE dish ids the agent surfaced, in order
    card_reasons: dict[str, str] = field(default_factory=dict)  # localized reasons from recommend()


# ---- tool declarations (JSON Schema; the provider adapter converts them to its own format) ----
TOOLS: list[dict[str, Any]] = [
    {"name": "search_dishes",
     "description": "Search the menu for dishes the customer can have. Only dishes that pass the allergy check are returned.",
     "parameters": {"type": "object", "additionalProperties": False, "properties": {
         "query": {"type": "string", "maxLength": 80, "description": "dish or ingredient name"},
         "category": {"type": "string", "enum": list(CATEGORIES)},
         "max_kcal": {"type": "number", "exclusiveMinimum": 0},
         "limit": {"type": "integer", "minimum": 1, "maximum": 5}}}},
    {"name": "check_allergy",
     "description": "Get the allergy verdict for one dish for this customer: SAFE, CAUTION, DANGER or UNAVAILABLE.",
     "parameters": {"type": "object", "additionalProperties": False, "required": ["dish_id"],
                    "properties": {"dish_id": {"type": "string", "maxLength": 64, "description": "dish id or exact dish name"}}}},
    {"name": "get_budget",
     "description": "How many calories the customer has left today.",
     "parameters": {"type": "object", "additionalProperties": False, "properties": {}}},
    {"name": "recommend",
     "description": "Suggest dishes that fit the customer's budget, taste and time of day. Optional hunger level 1 to 5.",
     "parameters": {"type": "object", "additionalProperties": False, "properties": {
         "hunger": {"type": "integer", "minimum": 1, "maximum": 5}, "limit": {"type": "integer", "minimum": 1, "maximum": 3}}}},
]


class ArgError(ValueError):
    pass


def _check_args(args: Any, schema: dict) -> dict:
    if not isinstance(args, dict):
        raise ArgError("arguments must be an object")
    props = schema["properties"]
    unknown = set(args) - set(props)
    if unknown:
        raise ArgError(f"unknown argument: {sorted(unknown)[0]}")
    for req in schema.get("required", []):
        if req not in args:
            raise ArgError(f"missing argument: {req}")
    clean = {}
    for k, v in args.items():
        p = props[k]
        t = p["type"]
        if t == "string":
            if not isinstance(v, str):
                raise ArgError(f"{k} must be a string")
            v = v.strip()
            if len(v) > p.get("maxLength", 200):
                raise ArgError(f"{k} is too long")
            if "enum" in p and v not in p["enum"]:
                raise ArgError(f"{k} must be one of {p['enum']}")
        elif t == "integer":
            if isinstance(v, bool) or not isinstance(v, int) or not p["minimum"] <= v <= p["maximum"]:
                raise ArgError(f"{k} must be an integer from {p['minimum']} to {p['maximum']}")
        elif t == "number":
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not v > 0 or v != v or v == float("inf"):
                raise ArgError(f"{k} must be a positive number")
        clean[k] = v
    return clean


def _norm_text(text: str) -> str:
    cleaned = _APOSTROPHE_RE.sub("'", text).replace("\u200c", " ")
    return re.sub(r"\s+", " ", cleaned.strip().lower())


def _verdict(ctx: ToolContext, dish: dict) -> str:
    return guardian_result(dish, ctx.engine_profile, ctx.rules, ctx.now)["status"]


def _find(ctx: ToolContext, dish_id: str) -> dict | None:
    return next((d for d in ctx.dishes if d.get("id") == dish_id), None)


def _resolve_dish(ctx: ToolContext, ref: str) -> dict | None:
    """Resolve a dish by exact id first, then by unambiguous normalized English or Urdu dish name.
    Unknown or ambiguous names return None so check_allergy fails closed to UNAVAILABLE."""
    by_id = [d for d in ctx.dishes if d.get("id") == ref]
    if len(by_id) == 1:
        return by_id[0]
    if len(by_id) > 1:
        return None
    norm_ref = _norm_text(ref)
    if not norm_ref:
        return None
    matches = [
        d for d in ctx.dishes
        if _norm_text(str(d.get("nameEn") or "")) == norm_ref or _norm_text(str(d.get("nameUr") or "")) == norm_ref
    ]
    return matches[0] if len(matches) == 1 else None


def _session(ctx: ToolContext):
    src = ctx.session_src
    if not src:
        return None
    try:
        s = new_session(src.get("dailyCalorieGoal"), src.get("dietType"))
    except IntakeError:
        return None  # no goal: no budget, never a default
    s["consumed"] = list(src.get("consumed", []))
    return s


def _remaining(ctx: ToolContext) -> float | None:
    s = _session(ctx)
    return None if s is None else s["dailyGoal"] - sum(e["calories"] for e in s["consumed"])


def _offer(ctx: ToolContext, dish_id: str) -> None:
    rejected = set((ctx.fingerprint or {}).get("rejectedDishIds", []))
    if dish_id not in rejected and dish_id not in ctx.offered:
        ctx.offered.append(dish_id)


def _brief(d: dict, language: str = "en") -> dict:
    ur = str(d.get("nameUr") or "").strip()
    en = str(d.get("nameEn") or "").strip()
    name = (ur if language == "ur" and ur else en) or ur or d["id"]
    return {"dishId": d["id"], "name": name, "category": d.get("category"), "kcal": round(d.get("calories") or 0)}


def _search_dishes(ctx, a):
    q_tokens = _norm_text(a.get("query", "")).split()
    rejected = set((ctx.fingerprint or {}).get("rejectedDishIds", []))
    out = []
    for d in ctx.dishes:
        if d.get("id") in rejected or _verdict(ctx, d) != "SAFE":
            continue
        if a.get("category") and d.get("category") != a["category"]:
            continue
        cal = d.get("calories")
        if "max_kcal" in a and not (isinstance(cal, (int, float)) and not isinstance(cal, bool) and cal <= a["max_kcal"]):
            continue
        hay = _norm_text(" ".join([
            str(d.get("nameEn") or ""), str(d.get("nameUr") or ""),
            str(d.get("category") or ""), *map(str, d.get("ingredients") or []),
        ]))
        if q_tokens and not all(tok in hay for tok in q_tokens):
            continue
        out.append(d)
    out.sort(key=lambda d: d["id"])
    out = out[: a.get("limit", 3)]
    for d in out:
        _offer(ctx, d["id"])
    return {"dishes": [_brief(d, ctx.language) for d in out]}


def _check_allergy(ctx, a):
    d = _resolve_dish(ctx, a["dish_id"])
    dish_id = a["dish_id"] if d is None else d["id"]
    status = "UNAVAILABLE" if d is None else _verdict(ctx, d)  # unknown or ambiguous dish is never SAFE
    if status == "SAFE":
        _offer(ctx, dish_id)  # _offer itself skips rejected dishes
    out = {"dishId": dish_id, "status": status}
    if d is not None and dish_id in set((ctx.fingerprint or {}).get("rejectedDishIds", [])):
        out["previouslyRejected"] = True  # the customer's own preference, so the model does not re-suggest it
    return out


def _get_budget(ctx, a):
    r = _remaining(ctx)
    return {"goalSet": r is not None, "remainingKcal": None if r is None else round(r)}


def _recommend(ctx, a):
    s = _session(ctx)
    r = _remaining(ctx)
    goal = None if s is None else s["dailyGoal"]
    limit = a.get("limit", 3)

    def rank(q):
        eff_hunger = a.get("hunger") if a.get("hunger") is not None else ctx.hunger
        return recommend(ctx.dishes, lambda d: _verdict(ctx, d), goal=goal, remaining=r,
                         fingerprint=ctx.fingerprint, hour=ctx.hour, hunger=eff_hunger, query=q, limit=limit)

    by_id = {d["id"]: d for d in ctx.dishes}

    def pack(raw_items):
        packed = []
        for i in raw_items:
            _offer(ctx, i["dishId"])
            ctx.card_reasons[i["dishId"]] = reasons_text(i, ctx.language)[0]
            packed.append({**_brief(by_id[i["dishId"]], ctx.language), "reasonCodes": i["reasonCodes"]})
        return packed

    active_query = dict(ctx.query) if ctx.query else None
    res = rank(active_query)
    if not active_query:
        return {"status": res["status"], "dishes": pack(res["items"])}  # no filters requested: nothing to verify
    if res["status"] == "OK":
        return {"status": "OK", "queryMatched": True, "appliedFilters": sorted(active_query), "dishes": pack(res["items"])}
    # The requested filters cannot be satisfied (e.g. "spicy" when the menu has no spice data). Never present other
    # dishes as matching: report which filters failed, and offer SAFE dishes separately, labelled as alternatives.
    unmatched = sorted(k for k in active_query if rank({k: active_query[k]})["status"] == "NO_MATCH") or sorted(active_query)
    kept = {k: v for k, v in active_query.items() if k not in unmatched}
    alt = rank(kept) if kept else {"status": "NO_MATCH", "items": []}
    if alt["status"] == "NO_MATCH":
        kept, alt = {}, rank(None)
    return {"status": "NO_MATCH", "queryMatched": False, "unmatchedFilters": unmatched,
            "alternativesMatch": sorted(kept), "dishes": [], "alternatives": pack(alt["items"])}


_HANDLERS = {"search_dishes": _search_dishes, "check_allergy": _check_allergy, "get_budget": _get_budget, "recommend": _recommend}
_SCHEMAS = {t["name"]: t["parameters"] for t in TOOLS}


def run_tool(name: Any, args: Any, ctx: ToolContext) -> dict:
    """Run one tool call from the model. Never raises: errors come back as {"error": code} so the model can retry."""
    if not isinstance(name, str) or name not in _HANDLERS:
        return {"error": "unknown_tool"}
    try:
        clean = _check_args(args if args is not None else {}, _SCHEMAS[name])
    except ArgError as e:
        return {"error": "invalid_arguments", "detail": str(e)}
    try:
        return _HANDLERS[name](ctx, clean)
    except Exception as e:  # a failing tool must not take the conversation down
        log.warning("aria tool %s failed: %s", name, type(e).__name__)  # type only, no arguments or user data
        return {"error": "tool_failed"}


def dish_cards(ctx: ToolContext) -> list[dict]:
    """Cards for the dishes the agent surfaced. Second gate: each dish is checked again, so only SAFE and
    non-rejected dishes can appear."""
    s = _session(ctx)
    rejected = set((ctx.fingerprint or {}).get("rejectedDishIds", []))
    cards = []
    for dish_id in ctx.offered:
        if dish_id in rejected:
            continue
        d = _find(ctx, dish_id)
        if d is None or _verdict(ctx, d) != "SAFE":
            continue
        reason = ctx.card_reasons.get(dish_id)
        if not reason:
            fits = s is not None and evaluate_dish_budget(s, d)["status"] == "FITS"
            reason = T.REASON[ctx.language]["fits" if fits else "ok"].format(kcal=round(d.get("calories") or 0))
        cards.append({"dishId": dish_id, "reason": reason})
        if len(cards) == MAX_CARDS:
            break
    return cards
