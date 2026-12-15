"""Strict loader and deterministic renderer for shared bilingual fallback messages (FR-FBK-10).

Reads `shared/rules/fallback-messages.json` (delivered in PR #82) with strict schema,
placeholder, and safety-claim validation.

Safety & policy invariants:
- Zero LLM dependency.
- Never invents new message wording: uses only validated shared messages or existing `templates.py` fallbacks.
- Refuses to render policy-restricted allergen-reason keys (`allergen_alert`, `cross_contact_caution`)
  and sensitive placeholders (`allergen_name`) until team policy explicitly approves surfacing allergen
  reasons in conversational ARIA text.
- Fails safe to deterministic generic templates when the file is missing/malformed or inputs are invalid.
- Never substitutes `0` for missing/non-finite numeric values and never formats `None` or blank strings.
"""
from __future__ import annotations

import json
import logging
import math
import re
from functools import lru_cache
from pathlib import Path
from string import Formatter
from typing import Any, Callable

from . import templates as T

log = logging.getLogger("zaad.aria.fallback")

DEFAULT_FALLBACK_PATH = Path(__file__).resolve().parents[3] / "shared" / "rules" / "fallback-messages.json"
SUPPORTED_SCHEMA_VERSION = 1
SUPPORTED_LANGUAGES = ("en", "ur")
_URDU_RE = re.compile(r"[\u0600-\u06FF]")
_PARAM_NAME_RE = re.compile(r"^[a-z_]+$")

REQUIRED_MESSAGE_KEYS = frozenset({
    "suggest_safe_dish",
    "no_safe_dish",
    "allergen_alert",
    "cross_contact_caution",
    "calorie_reply",
    "calorie_over_budget",
    "safe_within_budget",
    "calorie_data_unavailable",
    "safety_data_unavailable",
    "unknown_question",
})

# Policy gate: allergen-specific conversational text remains disabled until FM approves surfacing
# allergen reasons outside the Guardian banner (see templates.py BLOCKED policy / FR-ALG-09).
POLICY_RESTRICTED_KEYS = frozenset({"allergen_alert", "cross_contact_caution"})
SENSITIVE_PLACEHOLDERS = frozenset({"allergen_name"})

STRING_PLACEHOLDERS = frozenset({"dish_name"})
NUMERIC_PLACEHOLDERS = frozenset({"dish_calories", "remaining_calories", "remaining_after"})
SUPPORTED_PLACEHOLDERS = STRING_PLACEHOLDERS | NUMERIC_PLACEHOLDERS
CALORIE_KEYS = frozenset({"calorie_reply", "calorie_over_budget", "safe_within_budget"})


class FallbackMessagesError(ValueError):
    """Raised when fallback-messages.json fails strict schema or safety validation."""


def _unique_object_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in pairs:
        if key in out:
            raise FallbackMessagesError(f"Duplicate JSON key: {key}")
        out[key] = value
    return out


def _normalize_language(language: Any) -> str:
    return "ur" if language == "ur" else "en"


def _default_safety_checker(text: str) -> bool:
    low = text.casefold()
    return any(claim.casefold() in low for claim in T.SAFETY_CLAIMS)


def _extract_placeholders(template: str) -> set[str]:
    fields: set[str] = set()
    try:
        parsed = list(Formatter().parse(template))
    except ValueError as exc:
        raise FallbackMessagesError("Malformed format template") from exc
    for _, field_name, format_spec, conversion in parsed:
        if field_name is not None:
            if not _PARAM_NAME_RE.fullmatch(field_name):
                raise FallbackMessagesError(f"Invalid placeholder name: {field_name!r}")
            if format_spec or conversion:
                raise FallbackMessagesError(f"Format spec/conversion not allowed: {field_name!r}")
            fields.add(field_name)
    return fields


def validate_fallback_messages(
    data: Any,
    *,
    safety_checker: Callable[[str], bool] | None = None,
) -> dict[str, dict[str, Any]]:
    """Validate parsed fallback-messages.json payload and return the validated `messages` map."""
    checker = safety_checker or _default_safety_checker
    if not isinstance(data, dict):
        raise FallbackMessagesError("Fallback payload must be a JSON object")
    if type(data.get("schemaVersion")) is not int or data["schemaVersion"] != SUPPORTED_SCHEMA_VERSION:
        raise FallbackMessagesError("Unsupported or missing schemaVersion")
    if data.get("languages") != list(SUPPORTED_LANGUAGES):
        raise FallbackMessagesError("languages must be ['en', 'ur']")
    messages = data.get("messages")
    if not isinstance(messages, dict):
        raise FallbackMessagesError("messages must be an object")
    if set(messages.keys()) != REQUIRED_MESSAGE_KEYS:
        raise FallbackMessagesError("messages keys do not match required contract")

    validated: dict[str, dict[str, Any]] = {}
    for key, entry in messages.items():
        if not isinstance(entry, dict) or set(entry.keys()) != {"parameters", "en", "ur"}:
            raise FallbackMessagesError(f"Invalid entry structure for {key}")
        params = entry["parameters"]
        if not isinstance(params, list) or not all(isinstance(p, str) and _PARAM_NAME_RE.fullmatch(p) for p in params):
            raise FallbackMessagesError(f"Invalid parameters list for {key}")
        if len(params) != len(set(params)):
            raise FallbackMessagesError(f"Duplicate parameters for {key}")

        sample_params = {p: "123" for p in params}
        for lang in SUPPORTED_LANGUAGES:
            text = entry[lang]
            if not isinstance(text, str) or not text.strip():
                raise FallbackMessagesError(f"Empty template for {key}.{lang}")
            found_fields = _extract_placeholders(text)
            if found_fields != set(params):
                raise FallbackMessagesError(f"Placeholder mismatch for {key}.{lang}")
            rendered = text.format(**sample_params)
            if "{" in rendered or "}" in rendered:
                raise FallbackMessagesError(f"Unescaped braces in {key}.{lang}")
            if checker(rendered):
                raise FallbackMessagesError(f"Prohibited safety claim in {key}.{lang}")
        if not _URDU_RE.search(entry["ur"]):
            raise FallbackMessagesError(f"Missing Urdu script in {key}.ur")
        validated[key] = {"parameters": list(params), "en": entry["en"], "ur": entry["ur"]}
    return validated


def load_fallback_messages(
    path: Path | str | None = None,
    *,
    safety_checker: Callable[[str], bool] | None = None,
) -> dict[str, dict[str, Any]]:
    """Strictly load and validate fallback messages from a JSON file."""
    target = DEFAULT_FALLBACK_PATH if path is None else Path(path)
    try:
        raw_text = target.read_text(encoding="utf-8")
    except OSError as exc:
        raise FallbackMessagesError(f"Cannot read fallback messages file: {type(exc).__name__}") from exc
    try:
        parsed = json.loads(raw_text, object_pairs_hook=_unique_object_pairs)
    except json.JSONDecodeError as exc:
        raise FallbackMessagesError("Malformed JSON in fallback messages file") from exc
    return validate_fallback_messages(parsed, safety_checker=safety_checker)


@lru_cache(maxsize=4)
def _cached_default_load(path_str: str) -> dict[str, dict[str, Any]] | None:
    try:
        return load_fallback_messages(Path(path_str))
    except FallbackMessagesError as exc:
        log.warning("fallback messages unavailable (%s): using built-in templates", type(exc).__name__)
        return None


def clear_fallback_cache() -> None:
    _cached_default_load.cache_clear()


def load_default_fallback_messages(
    path: Path | str | None = None,
    *,
    safety_checker: Callable[[str], bool] | None = None,
) -> dict[str, dict[str, Any]] | None:
    """Fail-safe loader: returns validated messages dict, or None if file is absent or invalid."""
    target = DEFAULT_FALLBACK_PATH if path is None else Path(path)
    if safety_checker is None:
        return _cached_default_load(str(target))
    try:
        return load_fallback_messages(target, safety_checker=safety_checker)
    except FallbackMessagesError as exc:
        log.warning("fallback messages unavailable (%s): using built-in templates", type(exc).__name__)
        return None


def _format_placeholder_value(name: str, value: Any) -> str | None:
    if name in SENSITIVE_PLACEHOLDERS or name not in SUPPORTED_PLACEHOLDERS:
        return None
    if name in STRING_PLACEHOLDERS:
        if not isinstance(value, str):
            return None
        cleaned = value.strip()
        if not cleaned or "{" in cleaned or "}" in cleaned:
            return None
        return cleaned
    if name in NUMERIC_PLACEHOLDERS:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
        if not math.isfinite(float(value)):
            return None
        return str(round(float(value)))
    return None


def _safe_generic_text(
    lang: str,
    messages: dict[str, dict[str, Any]] | None,
    preferred_key: str,
    checker: Callable[[str], bool],
    *,
    builtin_slot: str = "no_dishes",
) -> str:
    if isinstance(messages, dict):
        entry = messages.get(preferred_key)
        if (
            isinstance(entry, dict)
            and entry.get("parameters") == []
            and isinstance(entry.get(lang), str)
            and entry[lang].strip()
            and not checker(entry[lang])
        ):
            return entry[lang]
    return T.REPLY[lang][builtin_slot]


def render_fallback(
    key: str,
    language: Any,
    params: dict[str, Any] | None = None,
    *,
    messages: dict[str, dict[str, Any]] | None = None,
    safety_checker: Callable[[str], bool] | None = None,
) -> str:
    """Deterministically render an approved non-sensitive fallback message.

    Falls back safely when:
    - `messages` is unavailable/None
    - `key` is unknown or policy-restricted (`allergen_alert`, `cross_contact_caution`)
    - any required placeholder is missing, sensitive, blank, `None`, `bool`, or non-finite numeric
    - the rendered output contains unescaped braces or triggers a safety-claim check
    """
    lang = _normalize_language(language)
    checker = safety_checker or _default_safety_checker
    degraded_key = "calorie_data_unavailable" if key in CALORIE_KEYS else "no_safe_dish"
    builtin_slot = "safety_unavailable" if key == "safety_data_unavailable" else "no_dishes"

    if not isinstance(messages, dict) or not isinstance(key, str):
        return _safe_generic_text(lang, messages, degraded_key, checker, builtin_slot=builtin_slot)
    if key in POLICY_RESTRICTED_KEYS or key not in messages:
        return _safe_generic_text(lang, messages, "no_safe_dish", checker)

    entry = messages[key]
    declared_params = entry.get("parameters", [])
    template = entry.get(lang)
    if not isinstance(template, str) or not template.strip() or not isinstance(declared_params, list):
        return _safe_generic_text(lang, messages, degraded_key, checker)

    if any(p in SENSITIVE_PLACEHOLDERS for p in declared_params):
        return _safe_generic_text(lang, messages, "no_safe_dish", checker)

    provided = params if isinstance(params, dict) else {}
    formatted_params: dict[str, str] = {}
    for pname in declared_params:
        if pname not in provided:
            return _safe_generic_text(lang, messages, degraded_key, checker)
        clean_val = _format_placeholder_value(pname, provided[pname])
        if clean_val is None:
            return _safe_generic_text(lang, messages, degraded_key, checker)
        formatted_params[pname] = clean_val

    try:
        rendered = template.format(**formatted_params)
    except (KeyError, ValueError, IndexError):
        return _safe_generic_text(lang, messages, degraded_key, checker)

    if not rendered.strip() or "{" in rendered or "}" in rendered or checker(rendered):
        return _safe_generic_text(lang, messages, degraded_key, checker)
    return rendered
