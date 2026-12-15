"""Allergy Guardian: deterministic reference engine (S2-KF-09).

Authoritative implementation. The TypeScript mirror must return the same
status, matches, traces and reasons for every case in
shared/rules/test-cases/cases.json (NFR-ARCH-01, 02).

Standard library only. No LLM, no network, no clock (FR-ALG-08).
All rules come from shared/rules/safety-rules.json; nothing is hard-coded here
except the matching algorithm.

Dish input:
  {"ingredients": [str, ...],          # English or Urdu text
   "allergens": [allergen_id, ...],     # optional tags declared on the dish; any match = DANGER
   "dataStatus": "verified" | "stale" | anything else (= unverified),
   "traces": [{"allergenId": str, "flag": str}, ...]   # optional}
Profile input:
  {"allergens": [allergen_id, ...]}      # [] = user declared no allergens

Rule: missing, stale, unverified or malformed data never gives SAFE (UNAVAILABLE).
Precedence: DANGER > UNAVAILABLE > CAUTION > SAFE.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

DEFAULT_RULES = Path(__file__).resolve().parents[3] / "shared" / "rules" / "safety-rules.json"


def load_default_rules() -> dict:
    with open(DEFAULT_RULES, encoding="utf-8") as f:
        return json.load(f)


# Urdu word characters for boundaries: letters and marks only, excluding Urdu punctuation (، ؛ ؟ ۔)
# which share the \u0600-\u06FF block and must act as word boundaries on comma-separated Urdu ingredients.
_UR_WORD = "\u0610-\u061A\u0620-\u065F\u066E-\u06D3\u06D5-\u06FF"


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\u200c", " ").strip().lower())


def _term_index(rules: dict) -> list[tuple[str, str, re.Pattern]]:
    """(term, allergenId, pattern), longest term first so output is stable."""
    plurals = "|".join(rules["matching"]["pluralSuffixes"])
    out = []
    for a in rules["allergens"]:
        terms = set(a["hiddenNames"]) | set(a["directNames"]) | {a["nameEn"].lower()}
        urdu = set(a.get("namesUr", {}).values()) | ({a["nameUr"]} if a.get("nameUr") else set())
        for t in terms:
            t = _norm(t)
            pat = re.compile(r"(?<![a-z0-9])" + re.escape(t).replace(r"\ ", r"\s+") + r"(?:" + plurals + r")?(?![a-z0-9])")
            out.append((t, a["id"], pat))
        for t in urdu:  # Urdu ingredient text (FR-ALG-11): whole token only, no plural rule
            t = _norm(t)
            pat = re.compile(rf"(?<![{_UR_WORD}])" + re.escape(t).replace(r"\ ", r"\s+") + rf"(?![{_UR_WORD}])")
            out.append((t, a["id"], pat))
    out.sort(key=lambda x: (-len(x[0]), x[0], x[1]))
    return out


def _rule(rules: dict, condition: str) -> dict:
    return next(r for r in rules["riskRules"] if r["condition"] == condition)


def _result(rules: dict, status: str, condition: str, matches, traces, reasons) -> dict:
    r = _rule(rules, condition)
    return {
        "status": status,
        "blocked": r["blocked"],
        "requiresStaffConfirmation": r["requiresStaffConfirmation"],
        "matches": sorted(matches, key=lambda m: (m["allergenId"], m["term"], m["ingredient"])),
        "traces": sorted(traces, key=lambda t: (t["allergenId"], t["flag"])),
        "reasons": sorted(reasons),
        "rulesVersion": rules["rulesVersion"],
    }


def evaluate_dish(dish, profile, rules: dict) -> dict:
    known = {a["id"] for a in rules["allergens"]}
    flags = set(rules["traceFlags"])
    reasons: set[str] = set()

    # ---- profile ----
    profile_ids: list[str] = []
    if not isinstance(profile, dict) or not isinstance(profile.get("allergens"), list):
        reasons.add("no_profile")
    else:
        for x in profile["allergens"]:
            if isinstance(x, str) and x in known:
                profile_ids.append(x)
            else:
                reasons.add("unknown_allergen_id")

    # ---- dish ----
    ingredients: list[str] = []
    traces: list[dict] = []
    declared_ids: set[str] = set()
    if not isinstance(dish, dict):
        reasons.add("invalid_dish_data")
    else:
        ing = dish.get("ingredients")
        if not isinstance(ing, list) or len(ing) == 0:
            reasons.add("missing_ingredients")
        else:
            for i in ing:
                if isinstance(i, str) and _norm(i):
                    ingredients.append(_norm(i))
                else:
                    reasons.add("invalid_dish_data")
        declared = dish.get("allergens", [])
        if not isinstance(declared, list):
            reasons.add("invalid_dish_data")
            declared = []
        for d in declared:
            if isinstance(d, str) and d in known:
                declared_ids.add(d)
            else:
                reasons.add("invalid_dish_data")
        status = dish.get("dataStatus")
        if status == "stale":
            reasons.add("stale_data")
        elif status != "verified":
            reasons.add("unverified_data")
        raw_traces = dish.get("traces", [])
        if not isinstance(raw_traces, list):
            reasons.add("invalid_dish_data")
            raw_traces = []
        for t in raw_traces:
            if (isinstance(t, dict)
                    and isinstance(t.get("flag"), str) and t.get("flag") in flags
                    and isinstance(t.get("allergenId"), str) and t.get("allergenId") in known):
                traces.append({"allergenId": t["allergenId"], "flag": t["flag"]})
            else:
                reasons.add("invalid_dish_data")

    # ---- matching (only the user's allergens) ----
    wanted = set(profile_ids)
    matches: list[dict] = []
    seen = set()
    for ingredient in ingredients:
        for term, aid, pat in _term_index(rules):
            if aid in wanted and pat.search(ingredient) and (aid, term, ingredient) not in seen:
                seen.add((aid, term, ingredient))
                matches.append({"allergenId": aid, "term": term, "ingredient": ingredient})
    for aid in sorted(declared_ids & wanted):  # allergen tags entered on the dish (FR-MENU-03)
        matches.append({"allergenId": aid, "term": "declared_tag", "ingredient": ""})
    # keep only the most specific term ("soy sauce", not also "soy")
    matches = [m for m in matches
               if not any(o is not m and o["allergenId"] == m["allergenId"] and o["ingredient"] == m["ingredient"]
                          and m["term"] != o["term"] and m["term"] in o["term"] for o in matches)]
    relevant_traces = [{"allergenId": a_id, "flag": fl}
                       for a_id, fl in sorted({(t["allergenId"], t["flag"]) for t in traces if t["allergenId"] in wanted})]

    # ---- verdict ----
    if matches:
        return _result(rules, "DANGER", "confirmed_match", matches, relevant_traces, reasons)
    if reasons:
        return _result(rules, "UNAVAILABLE", "data_missing_stale_or_unverified", [], relevant_traces, reasons)
    if relevant_traces:
        return _result(rules, "CAUTION", "trace_or_cross_contact_flag", [], relevant_traces, reasons)
    return _result(rules, "SAFE", "no_match_no_trace", [], [], reasons)
