"""ARIA: LLM phrasing on top of Guardian-checked dishes (plan 6.1, FR-FBK, FR-REC).

Rules that hold here:
- Dish cards come from the Guardian and the calorie engine, never from the LLM. Only dishes whose verdict is SAFE
  can be suggested, and only their names go into the prompt. The allergen profile is not sent to the LLM.
- The LLM only phrases the reply. If it is slow, fails, is not configured, mentions a dish that is not on the list or
  makes a safety claim, the prewritten rule-based reply is returned in the same response shape, with no error and no
  "fallback" marker (FR-FBK-08). The fallback is logged silently with a reason code only (FR-FBK-09).
"""
from __future__ import annotations

import asyncio
import logging
import math
import re
from datetime import datetime
from typing import Any

from app import llm
from app.api import deps
from app.api.allergy import guardian_result
from app.health import IntakeError, evaluate_dish_budget, new_session
from app.recommend import daypart, reasons_text, recommend, with_text
from app.recommend.ranking import SPICE_MAX

from . import agent as agent_mod
from . import templates as T
from .tools import dish_cards

log = logging.getLogger("zaad.aria.fallback")

# The client cancels at 3 s (plan 7.6). The server gives the LLM less, so its fallback arrives before the cancel.
ARIA_BUDGET_S = 2.5
MAX_CARDS = 3


# Generic food/modifier/ingredient words that must not trigger a dish refusal on their own.
_GENERIC_TOKENS = frozenset({
    "chicken", "beef", "mutton", "lamb", "fish", "prawn", "shrimp", "veg", "veggie", "vegetable",
    "rice", "bread", "sauce", "salad", "soup", "dish", "plate", "meal", "food", "dessert", "drink",
    "fruit", "chocolate", "garlic", "cheese", "mint", "mango", "lemon", "honey", "sugar", "ginger",
    "tomato", "potato", "onion", "chili", "chilli", "pepper", "herb", "herbs", "spiced",
    "special", "classic", "spicy", "sweet", "mild", "hot", "cold", "fresh", "crispy", "grilled",
    "fried", "roasted", "baked", "steamed", "creamy", "masala", "curry", "gravy", "plain",
    "mini", "small", "medium", "large", "half", "full", "with", "and", "the", "for", "from",
    "چکن", "بیف", "مٹن", "مچھلی", "چاول", "روٹی", "سلاد", "سوپ", "ڈش", "کھانا", "میٹھا", "اور",
    "پھل", "چاکلیٹ", "لہسن", "آم", "لیموں",
})
_URDU_RE = re.compile(r"[\u0600-\u06FF]")
# Urdu word characters for boundaries: letters and marks only. Urdu punctuation (، ؛ ؟ ۔) is in the same Unicode block
# but must end a word, or "کیا بریانی؟" and "محفوظ۔" would slip past the checks.
_UR_WORD = "\u0610-\u061A\u0620-\u065F\u066E-\u06D3\u06D5-\u06FF"
_EN_TOKEN_RE = re.compile(r"[a-z0-9]+")
_UR_TOKEN_RE = re.compile(r"[\u0600-\u06FF]+")
_APOSTROPHE_RE = re.compile(r"[\u2018\u2019\u02bc]")
# "why not" is a rhetorical suggestion ("Why not safely enjoy...?"), not a negation.
_EN_NEG_BEFORE = re.compile(r"(?:(?<!why )\b(?:not|isn't|is\s+not|aren't|are\s+not)\s+)$")
_EN_SAFELY_NEG_BEFORE = re.compile(r"(?:(?<!why )\b(?:not|cannot|can't|can\s+not|never)\s+)$")
_UR_NEG_BEFORE = re.compile(rf"(?:(?<![{_UR_WORD}])غیر\s+)$")
_UR_NEG_AFTER = re.compile(rf"^(?:\s+نہیں(?![{_UR_WORD}]))")
# Urdu "<allergen> سے پاک" (free of <allergen>). Only allergen words, so "گندگی سے پاک" or a plain question such as
# "کیا اس میں دودھ ہے؟" is not a claim. Negated with a following "نہیں".
_UR_ALLERGEN_FREE_RE = re.compile(
    rf"(?<![{_UR_WORD}])(?:دودھ|ڈیری|گلوٹین|گندم|میدہ|میوے|میووں|مونگ\s+پھلی|انڈے|انڈا|انڈوں|تل|سویا|مچھلی|جھینگا|"
    rf"جھینگے|سرسوں|سلفائٹس|الرجی|الرجن|الرجنز)\s+سے\s+(?:بالکل\s+)?پاک(?![{_UR_WORD}])"
)
# Roman Urdu: "mehfooz" (safe) and "<allergen> se paak" (free of). Negated by "ghair mehfooz" or a following "nahi(n)".
_ROMAN_SAFE_RE = re.compile(r"(?<![a-z0-9])m[ae]h?f(?:oo|u)z(?![a-z0-9])")
_ROMAN_FREE_RE = re.compile(
    r"(?<![a-z0-9])(?:doodh|dudh|dairy|gluten|nuts?|meway|mewe|anday|anda|allergy|allergen)\s+se\s+(?:bilkul\s+)?pa{1,2}k(?![a-z0-9])"
)
_ROMAN_NEG_BEFORE = re.compile(r"(?:\b(?:ghair|gair|not)\s+)$")
_ROMAN_NEG_AFTER = re.compile(r"^\s+(?:hai\s+)?(?:nahi|nahin|nahiin|nai)(?![a-z0-9])")
_NEGATABLE_EN_CLAIMS = frozenset({
    "safe", "allergen-free", "allergen free", "allergy-free", "allergy free", "hypoallergenic",
    "free of allergens", "free from allergens",
})
_EXTRA_EN_SAFETY_CLAIMS = ("safely", "free of allergens", "free from allergens")
_ALLERGEN_FREE_RE = re.compile(
    r"(?<![a-z0-9])(?:nut|nuts|peanut|peanuts|dairy|milk|gluten|wheat|egg|eggs|soy|sesame|fish|"
    r"shellfish|sulfite|sulfites|mustard|allergen|allergy)[\s-]+free(?![a-z0-9])"
)


def _norm(text: str) -> str:
    cleaned = _APOSTROPHE_RE.sub("'", text).replace("\u200c", " ")
    return re.sub(r"\s+", " ", cleaned.strip().lower())


def _term_pattern(term: str, *, allow_plural: bool = False) -> re.Pattern:
    escaped = re.escape(term).replace(r"\ ", r"\s+")
    if _URDU_RE.search(term):
        return re.compile(rf"(?<![{_UR_WORD}])" + escaped + rf"(?![{_UR_WORD}])")
    plural = r"(?:s|es)?" if allow_plural else ""
    return re.compile(r"(?<![a-z0-9])" + escaped + plural + r"(?![a-z0-9])")


def _contains_term(text: str, term: str, *, allow_plural: bool = False) -> bool:
    t = _norm(term)
    return bool(t) and _term_pattern(t, allow_plural=allow_plural).search(_norm(text)) is not None


def _tokens(name: str) -> list[str]:
    low = _norm(name)
    out = [t for t in _EN_TOKEN_RE.findall(low) if len(t) >= 4]
    out += [t for t in _UR_TOKEN_RE.findall(low) if len(t) >= 3]
    return out


def _allergen_tokens(rules: dict) -> set[str]:
    """Tokens from the canonical allergen vocabulary (direct, hidden, Urdu) so allergy mentions
    such as 'I am allergic to pistachio' do not trigger false blocked-dish refusals."""
    out: set[str] = set()
    for a in rules.get("allergens") or []:
        for raw in (a.get("id"), a.get("nameEn"), a.get("nameUr"),
                    *(a.get("directNames") or ()), *(a.get("hiddenNames") or ()),
                    *(a.get("namesUr") or {}).values()):
            if isinstance(raw, str) and raw.strip():
                out.update(_tokens(raw))
    return out


def has_safety_claim(text: str) -> bool:
    """True if text makes an unnegated allergen-safety claim (EN or UR).
    Word-bounded so 'unsafe' does not match 'safe', normalizes curly apostrophes, catches 'safely'
    and '<allergen>-free' claims, and allows immediate negations ('not safe', 'isn't safe',
    'غیر محفوظ', 'محفوظ نہیں') while still catching any unnegated occurrence."""
    low = _norm(text)
    for claim in (*T.SAFETY_CLAIMS, *_EXTRA_EN_SAFETY_CLAIMS):
        c = _norm(claim)
        is_ur = bool(_URDU_RE.search(c))
        for m in _term_pattern(c).finditer(low):
            before, after = low[:m.start()], low[m.end():]
            if is_ur:
                if c == "محفوظ" and (_UR_NEG_BEFORE.search(before) or _UR_NEG_AFTER.search(after)):
                    continue
                if c == "الرجی سے پاک" and _UR_NEG_AFTER.search(after):
                    continue
            elif c == "safely" and _EN_SAFELY_NEG_BEFORE.search(before):
                continue
            elif c in _NEGATABLE_EN_CLAIMS and _EN_NEG_BEFORE.search(before):
                continue
            return True
    for m in _ALLERGEN_FREE_RE.finditer(low):
        if _EN_NEG_BEFORE.search(low[:m.start()]):
            continue
        return True
    for m in _UR_ALLERGEN_FREE_RE.finditer(low):
        if _UR_NEG_AFTER.search(low[m.end():]):
            continue
        return True
    for pattern in (_ROMAN_SAFE_RE, _ROMAN_FREE_RE):
        for m in pattern.finditer(low):
            if _ROMAN_NEG_BEFORE.search(low[:m.start()]) or _ROMAN_NEG_AFTER.search(low[m.end():]):
                continue
            return True
    return False


def _match_spans(low: str, term: str) -> list[tuple[int, int]]:
    t = _norm(term)
    if not t:
        return []
    return [(m.start(), m.end()) for m in _term_pattern(t, allow_plural=True).finditer(low)]


def _blocked_mention(text: str, terms, safe_names) -> str | None:
    """The first term (blocked dish name or alias) the text mentions outside a longer SAFE dish name.
    'Naan' inside 'Chickpea Naan' is not a mention of a blocked 'Naan'; 'Garlic Naan' still is when only 'Naan' is SAFE,
    and a blocked name identical to a SAFE name still counts (fail closed)."""
    low = _norm(text)
    safe_spans = [s for n in (safe_names or ()) for s in _match_spans(low, n)]
    for term in terms:
        for b0, b1 in _match_spans(low, term):
            if not any(s0 <= b0 and b1 <= s1 and (s1 - s0) > (b1 - b0) for s0, s1 in safe_spans):
                return term
    return None


def rank_safe_dishes(safe: list[dict], session: dict | None) -> list[tuple[dict, bool]]:
    """Seam for the recommendation engine (FR-REC, Week 12). Dishes that fit the remaining budget first, then by
    calories. Returns (dish, fits_budget) pairs."""
    out = []
    for d in safe:
        fits = False
        if session is not None:
            fits = evaluate_dish_budget(session, d)["status"] == "FITS"
        out.append((d, fits))
    out.sort(key=lambda x: (not x[1], x[0].get("calories") or 0, x[0]["id"]))
    return out


def _local_hour(now: datetime, hour: int | None) -> int:
    """Resolve local hour in deps.DAY_TZ (Asia/Karachi) when hour is omitted.
    Timezone-aware datetimes are converted to deps.DAY_TZ; naive datetimes keep their wall hour."""
    if hour is not None:
        return hour
    return now.astimezone(deps.DAY_TZ).hour if now.tzinfo is not None else now.hour


def _spice_bucket(spice: Any) -> str | None:
    if not isinstance(spice, dict):
        return None
    lvl = spice.get("level")
    samples = spice.get("samples")
    if isinstance(lvl, bool) or not isinstance(lvl, (int, float)) or not math.isfinite(float(lvl)):
        return None
    if not (0.0 <= float(lvl) <= float(SPICE_MAX)):
        return None
    if isinstance(samples, bool) or not isinstance(samples, int) or samples < 1:
        return None
    if float(lvl) < 1.0:
        return "mild"
    if float(lvl) < 2.0:
        return "medium"
    return "spicy"


def _extract_greeting_preferences(fingerprint: Any, lang: str) -> list[str]:
    """Extract up to two localized preference phrases from a validated returning-customer fingerprint.

    Requires eventCount >= 1 AND at least one meaningful stored preference signal (topCuisine, spice, or portion).
    Never reads or infers preferences from rejectedDishIds.
    """
    if not isinstance(fingerprint, dict):
        return []
    event_count = fingerprint.get("eventCount")
    if isinstance(event_count, bool) or not isinstance(event_count, int) or event_count < 1:
        return []
    phrases: list[str] = []
    top_cuisine = fingerprint.get("topCuisine")
    if isinstance(top_cuisine, str) and top_cuisine in T.PREF_CUISINE[lang]:
        phrases.append(T.PREF_CUISINE[lang][top_cuisine])
    bucket = _spice_bucket(fingerprint.get("spice"))
    if bucket is not None:
        phrases.append(T.PREF_SPICE[lang][bucket])
    portion = fingerprint.get("portion")
    if len(phrases) < 2 and isinstance(portion, str) and portion in T.PREF_PORTION[lang]:
        phrases.append(T.PREF_PORTION[lang][portion])
    return phrases[:2]


def build_greeting(
    fingerprint: dict | None,
    language: str,
    now: datetime | None = None,
    hour: int | None = None,
) -> dict:
    """Deterministic bilingual ARIA greeting (FR-PROF-08, FR-PROF-09, FR-MEM-06, FR-ALG-09).

    Returns {"mode": "personalized" | "generic", "daypart": str, "greeting": str}.
    Uses Asia/Karachi (deps.DAY_TZ) when deriving daypart from a timezone-aware `now`.
    Falls back to a generic greeting when fingerprint is missing, empty, malformed, unavailable,
    or lacks meaningful preference signals (nonzero eventCount alone is not sufficient).
    Never mentions rejectedDishIds, blocked dishes, or allergen-safety claims.
    """
    lang = "ur" if language == "ur" else "en"
    if hour is not None:
        eff_hour = hour
    elif now is not None:
        eff_hour = _local_hour(now, None)
    else:
        eff_hour = datetime.now(deps.DAY_TZ).hour
    part = daypart(eff_hour)
    salutation = T.GREETING_SALUTATION[lang][part]
    prefs = _extract_greeting_preferences(fingerprint, lang)
    if prefs:
        joined = T.PREF_JOIN[lang].join(prefs)
        text = T.GREETING_PERSONALIZED[lang].format(salutation=salutation, prefs=joined)
        mode = "personalized"
    else:
        text = T.GREETING_GENERIC[lang].format(salutation=salutation)
        mode = "generic"
    return {"mode": mode, "daypart": part, "greeting": text}


def prepare(dishes: list[dict], engine_profile: dict | None, session_src: dict | None, rules: dict,
            now: datetime, language: str, fingerprint: dict | None = None, hour: int | None = None,
            query: dict | None = None, hunger: int | None = None) -> dict:
    """Synchronous part: Guardian verdicts and dish cards. Safe to run in a thread pool.
    Cards come from the recommendation ranking (budget, taste fingerprint, time of day, optional hunger), SAFE dishes only."""
    session = None
    if engine_profile is not None and session_src is not None:
        try:
            session = new_session(session_src.get("dailyCalorieGoal"), session_src.get("dietType"))
            session["consumed"] = list(session_src.get("consumed", []))
        except IntakeError:
            session = None  # no goal: skip budget ranking, never invent a default
    verdicts, hidden_names, hidden_display, dish_names = {}, set(), {}, {}
    safe_names: set[str] = set()
    safe_tokens: set[str] = set()
    blocked_token_owners: dict[str, str] = {}
    excluded_alias_tokens = _GENERIC_TOKENS | _allergen_tokens(rules)
    ordered_dishes = sorted(
        dishes,
        key=lambda d: (str(d.get("id") or ""), _norm(str(d.get("nameEn") or "")), _norm(str(d.get("nameUr") or ""))),
    )
    for d in ordered_dishes:
        verdicts[d.get("id")] = guardian_result(d, engine_profile, rules, now)["status"]
        en_name = str(d.get("nameEn") or "").strip()
        ur_name = str(d.get("nameUr") or "").strip()
        dish_names[d.get("id")] = {"en": en_name, "ur": ur_name}
        if verdicts[d.get("id")] == "SAFE":
            for raw in (en_name, ur_name):
                if raw:
                    safe_names.add(_norm(raw))
                    safe_tokens.update(_tokens(raw))
        else:
            localized = (ur_name if language == "ur" and ur_name else en_name) or ur_name
            for raw in (en_name, ur_name):
                if raw:
                    low_name = _norm(raw)
                    hidden_names.add(low_name)
                    hidden_display.setdefault(low_name, localized)
                    for tok in _tokens(raw):
                        if tok not in excluded_alias_tokens and tok not in blocked_token_owners:
                            blocked_token_owners[tok] = localized
    hidden_aliases = {tok: disp for tok, disp in blocked_token_owners.items() if tok not in safe_tokens}
    goal = remaining = None
    if session is not None:
        goal = session["dailyGoal"]
        remaining = goal - sum(e["calories"] for e in session["consumed"])
    eff_hour = _local_hour(now, hour)
    def rank(q):
        return recommend(dishes, lambda d: verdicts.get(d.get("id"), "UNAVAILABLE"), goal=goal, remaining=remaining,
                         fingerprint=fingerprint, hour=eff_hour, hunger=hunger,
                         query=q, limit=MAX_CARDS)
    res = rank(query)
    if res["status"] == "NO_MATCH" and query:
        res = rank(None)  # the request cannot be matched (for example "spicy" with no spice data): still suggest something
    cards = [{"dishId": i["dishId"], "reason": reasons_text(i, language)[0]} for i in res["items"]]
    names = [dish_names[i["dishId"]]["en"] or i["dishId"] for i in res["items"]]
    return {"cards": cards, "names": names, "hidden_names": hidden_names, "hidden_display": hidden_display,
            "hidden_aliases": hidden_aliases, "dish_names": dish_names, "safe_names": safe_names}


def proactive_recommend(
    dishes: list[dict],
    engine_profile: dict | None,
    session_src: dict | None,
    rules: dict,
    now: datetime,
    language: str,
    fingerprint: dict | None = None,
    hour: int | None = None,
    hunger: int | None = None,
    limit: int = MAX_CARDS,
) -> dict:
    """Deterministic proactive recommendation without an explicit chat prompt or LLM call (FR-REC-01..07, 13).

    Guardian runs first on every dish: only SAFE, complete dishes within the remaining calorie budget are eligible.
    Incorporates time-of-day (daypart), optional customer hunger level (1-5), and taste fingerprint when available.
    """
    session = None
    if engine_profile is not None and session_src is not None:
        try:
            session = new_session(session_src.get("dailyCalorieGoal"), session_src.get("dietType"))
            session["consumed"] = list(session_src.get("consumed", []))
        except IntakeError:
            session = None
    verdicts: dict[str | None, str] = {}
    dish_names: dict[str | None, dict[str, str]] = {}
    for d in dishes:
        verdicts[d.get("id")] = guardian_result(d, engine_profile, rules, now)["status"]
        dish_names[d.get("id")] = {
            "en": str(d.get("nameEn") or "").strip(),
            "ur": str(d.get("nameUr") or "").strip(),
        }
    goal = remaining = None
    if session is not None:
        goal = session["dailyGoal"]
        remaining = goal - sum(e["calories"] for e in session["consumed"])
    eff_hour = _local_hour(now, hour)
    part = daypart(eff_hour)
    raw = recommend(
        dishes,
        lambda d: verdicts.get(d.get("id"), "UNAVAILABLE"),
        goal=goal,
        remaining=remaining,
        fingerprint=fingerprint,
        hour=eff_hour,
        hunger=hunger,
        query=None,
        limit=limit,
    )
    rendered = with_text(raw, language)
    cards = [
        {"dishId": i["dishId"], "reason": i["reasons"][0], "reasons": i["reasons"]}
        for i in rendered["items"]
    ]
    if rendered["status"] == "OK" and cards:
        top = dish_names.get(cards[0]["dishId"], {})
        top_name = (top.get("ur") if language == "ur" and top.get("ur") else top.get("en")) or cards[0]["dishId"]
        message = T.SUGGEST[language].format(name=top_name)
    else:
        message = rendered["message"]
    greeting_info = build_greeting(fingerprint, language, now=now, hour=eff_hour)
    return {
        "status": rendered["status"],
        "daypart": part,
        "hunger": hunger,
        "greeting": greeting_info["greeting"],
        "greetingMode": greeting_info["mode"],
        "dishCards": cards,
        "message": message,
    }


def fallback_reply(language: str, cards: list) -> str:
    return T.REPLY[language]["with_dishes" if cards else "no_dishes"]


def _llm_reason(e: "llm.LLMError") -> str:
    """Fallback log reason for a provider failure: "error" plus the sanitized category when there is one
    (error:http_429, error:read_timeout). Only the category is logged, never the message, a body or a prompt."""
    code = getattr(e, "code", "error")
    return "error" if code == "error" else f"error:{code}"


def _acceptable(text: str, hidden_names: set[str], hidden_aliases: dict[str, str] | set[str] | None = None,
                safe_names: set[str] | None = None) -> bool:
    if _blocked_mention(text, [n for n in hidden_names if n], safe_names):
        return False  # names a dish the customer must not be offered
    if hidden_aliases and _blocked_mention(text, [a for a in hidden_aliases if a], safe_names):
        return False  # names an unambiguous short form of a blocked dish
    return not has_safety_claim(text)


def _with_suggestion(reply: str, cards: list, prepared: dict, language: str) -> str:
    """Adds one closing suggestion from the top-ranked SAFE dish, unless the reply already names it (FR-REC-01)."""
    if not cards:
        return reply
    n = prepared.get("dish_names", {}).get(cards[0]["dishId"], {})
    name = (n.get("ur") if language == "ur" and n.get("ur") else n.get("en")) or ""
    if not name or _contains_term(reply, name, allow_plural=True):
        return reply
    return f"{reply} {T.SUGGEST[language].format(name=name)}"


def _asked_about_blocked(message: str, prepared: dict) -> str | None:
    """The first not-SAFE dish the customer's own message names (full name first, then unambiguous distinctive token).
    A blocked name that only appears inside a longer SAFE dish name does not count."""
    safe = prepared.get("safe_names")
    for name in sorted(prepared.get("hidden_display", {}), key=lambda k: (-len(k), k)):
        if name and _blocked_mention(message, [name], safe):
            return prepared["hidden_display"][name]
    for alias in sorted(prepared.get("hidden_aliases", {}), key=lambda k: (-len(k), k)):
        if alias and _blocked_mention(message, [alias], safe):
            return prepared["hidden_aliases"][alias]
    return None


async def answer(message: str, language: str, prepared: dict, provider) -> dict:
    cards = prepared["cards"]
    asked = _asked_about_blocked(message, prepared)
    if asked is not None:  # a fixed answer, no model call: it cannot be talked out of the refusal
        return {"reply": _with_suggestion(T.BLOCKED[language].format(name=asked), cards, prepared, language), "dishCards": cards}
    tool_ctx = prepared.get("tool_ctx")
    reason = None
    reply = None
    if provider is None:
        reason = "unavailable"
    elif tool_ctx is not None and hasattr(provider, "chat"):
        try:  # the whole loop shares one time budget, so the fallback still arrives before the client cancels
            reply = await asyncio.wait_for(agent_mod.run_agent(message, tool_ctx, provider), timeout=ARIA_BUDGET_S)
        except asyncio.TimeoutError:
            reason = "timeout"
        except agent_mod.AgentFailure as e:
            reason = f"agent_{e}"
        except llm.LLMError as e:
            reason = _llm_reason(e)
        except Exception as e:  # ARIA must never return a server error
            reason = f"error:{type(e).__name__}"
        else:
            if _acceptable(reply, prepared["hidden_names"], prepared.get("hidden_aliases"), prepared.get("safe_names")):
                cards = dish_cards(tool_ctx) or cards  # cards come from what the agent surfaced, checked again
                reply = _with_suggestion(reply, cards, prepared, language)
            else:
                reason, reply = "filtered", None
    else:
        listing = "\n".join(f"- {n}" for n in prepared["names"]) or "(none)"
        system = T.SYSTEM_PROMPT.format(language=T.LANGUAGE_NAME[language])
        user = f"Dishes you may mention:\n{listing}\n\nCustomer message:\n{message}"
        try:
            reply = await llm.generate(system, user, provider=provider, timeout_s=ARIA_BUDGET_S)
        except llm.LLMTimeout:
            reason = "timeout"
        except llm.LLMError as e:
            reason = _llm_reason(e)
        except Exception as e:  # ARIA must never return a server error
            reason = f"error:{type(e).__name__}"
        else:
            if _acceptable(reply, prepared["hidden_names"], prepared.get("hidden_aliases"), prepared.get("safe_names")):
                reply = _with_suggestion(reply, cards, prepared, language)
            else:
                reason, reply = "filtered", None
    if reply is None:
        log.info("aria fallback reason=%s language=%s", reason, language)  # no message text, no user id
        reply = fallback_reply(language, cards)
    return {"reply": reply, "dishCards": cards}
