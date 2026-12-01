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
from datetime import datetime

from app import llm
from app.api.allergy import guardian_result
from app.health import IntakeError, evaluate_dish_budget, new_session

from . import agent as agent_mod
from . import templates as T
from .tools import dish_cards

log = logging.getLogger("zaad.aria.fallback")

# The client cancels at 3 s (plan 7.6). The server gives the LLM less, so its fallback arrives before the cancel.
ARIA_BUDGET_S = 2.5
MAX_CARDS = 3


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


def prepare(dishes: list[dict], engine_profile: dict | None, session_src: dict | None, rules: dict,
            now: datetime, language: str) -> dict:
    """Synchronous part: Guardian verdicts and dish cards. Safe to run in a thread pool."""
    session = None
    if engine_profile is not None and session_src is not None:
        try:
            session = new_session(session_src.get("dailyCalorieGoal"), session_src.get("dietType"))
            session["consumed"] = list(session_src.get("consumed", []))
        except IntakeError:
            session = None  # no goal: skip budget ranking, never invent a default
    safe, hidden_names, hidden_display = [], set(), {}
    for d in dishes:
        if guardian_result(d, engine_profile, rules, now)["status"] == "SAFE":
            safe.append(d)
        else:
            for k in ("nameEn", "nameUr"):
                if d.get(k):
                    hidden_names.add(str(d[k]).strip().lower())
                    hidden_display[str(d[k]).strip().lower()] = str(d[k]).strip()
    ranked = rank_safe_dishes(safe, session)[:MAX_CARDS]
    cards = []
    for d, fits in ranked:
        kcal = round(d.get("calories") or 0)
        cards.append({"dishId": d["id"], "reason": T.REASON[language]["fits" if fits else "ok"].format(kcal=kcal)})
    names = [d.get("nameEn") or d["id"] for d, _ in ranked]
    return {"cards": cards, "names": names, "hidden_names": hidden_names, "hidden_display": hidden_display}


def fallback_reply(language: str, cards: list) -> str:
    return T.REPLY[language]["with_dishes" if cards else "no_dishes"]


def _acceptable(text: str, hidden_names: set[str]) -> bool:
    low = text.lower()
    if any(n and n in low for n in hidden_names):
        return False  # names a dish the customer must not be offered
    return not any(c in low for c in T.SAFETY_CLAIMS)


def _asked_about_blocked(message: str, prepared: dict) -> str | None:
    """The first not-SAFE dish the customer's own message names, longest name first, or None."""
    low = message.lower()
    for name in sorted(prepared.get("hidden_display", {}), key=len, reverse=True):
        if name and name in low:
            return prepared["hidden_display"][name]
    return None


async def answer(message: str, language: str, prepared: dict, provider) -> dict:
    cards = prepared["cards"]
    asked = _asked_about_blocked(message, prepared)
    if asked is not None:  # a fixed answer, no model call: it cannot be talked out of the refusal
        return {"reply": T.BLOCKED[language].format(name=asked), "dishCards": cards}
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
        except llm.LLMError:
            reason = "error"
        except Exception as e:  # ARIA must never return a server error
            reason = f"error:{type(e).__name__}"
        else:
            if _acceptable(reply, prepared["hidden_names"]):
                cards = dish_cards(tool_ctx) or cards  # cards come from what the agent surfaced, checked again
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
        except llm.LLMError:
            reason = "error"
        except Exception as e:  # ARIA must never return a server error
            reason = f"error:{type(e).__name__}"
        else:
            if not _acceptable(reply, prepared["hidden_names"]):
                reason, reply = "filtered", None
    if reply is None:
        log.info("aria fallback reason=%s language=%s", reason, language)  # no message text, no user id
        reply = fallback_reply(language, cards)
    return {"reply": reply, "dishCards": cards}
