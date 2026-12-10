from app.api import deps


def rules() -> dict:
    return deps._validate_rules(deps._load_rules())


def allergen_ids(loaded: dict | None = None) -> set[str]:
    validated = deps._validate_rules(rules() if loaded is None else loaded)
    return {a["id"] for a in validated["allergens"]}


def trace_flags(loaded: dict | None = None) -> set[str]:
    validated = deps._validate_rules(rules() if loaded is None else loaded)
    return set(validated["traceFlags"])
