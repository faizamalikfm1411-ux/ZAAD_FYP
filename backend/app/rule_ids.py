from functools import lru_cache

from app.guardian import load_default_rules


@lru_cache(maxsize=1)
def rules() -> dict:
    return load_default_rules()


def allergen_ids() -> set[str]:
    return {a["id"] for a in rules()["allergens"]}


def trace_flags() -> set[str]:
    return set(rules()["traceFlags"])
