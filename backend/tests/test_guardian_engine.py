import ast
import json
from pathlib import Path

import pytest

from app.guardian import evaluate_dish, load_default_rules

CASES = json.loads((Path(__file__).resolve().parents[2] / "shared/rules/test-cases/cases.json").read_text(encoding="utf-8"))
RULES = load_default_rules()


def test_case_count_and_unique_ids():
    ids = [c["id"] for c in CASES["cases"]]
    assert len(ids) == len(set(ids)) == CASES["count"] >= 60


@pytest.mark.parametrize("case", CASES["cases"], ids=lambda c: c["id"])
def test_case(case):
    r = evaluate_dish(case["input"]["dish"], case["input"]["profile"], RULES)
    e = case["expect"]
    assert r["status"] == e["status"], case["description"]
    assert sorted((m["allergenId"], m["term"]) for m in r["matches"]) == sorted(tuple(m) for m in e["matches"])
    assert sorted((t["allergenId"], t["flag"]) for t in r["traces"]) == sorted(tuple(t) for t in e["traces"])
    assert r["reasons"] == e["reasons"]


def test_danger_is_blocked_and_safe_is_not():
    d = {"ingredients": ["milk"], "dataStatus": "verified"}
    assert evaluate_dish(d, {"allergens": ["dairy"]}, RULES)["blocked"] is True
    s = evaluate_dish({"ingredients": ["rice"], "dataStatus": "verified"}, {"allergens": ["dairy"]}, RULES)
    assert s["blocked"] is False and not s["requiresStaffConfirmation"]


def test_caution_and_unavailable_need_staff():
    c = evaluate_dish({"ingredients": ["rice"], "dataStatus": "verified", "traces": [{"allergenId": "dairy", "flag": "shared_fryer"}]},
                      {"allergens": ["dairy"]}, RULES)
    u = evaluate_dish({"ingredients": [], "dataStatus": "verified"}, {"allergens": ["dairy"]}, RULES)
    assert c["requiresStaffConfirmation"] and u["requiresStaffConfirmation"]


@pytest.mark.parametrize("bad_dish", [None, "milk", 5, {}, {"ingredients": "milk"}, {"ingredients": [1, 2], "dataStatus": "verified"}])
def test_garbage_never_safe(bad_dish):
    assert evaluate_dish(bad_dish, {"allergens": ["dairy"]}, RULES)["status"] in ("UNAVAILABLE", "DANGER")


@pytest.mark.parametrize("bad_profile", [None, {}, "dairy", {"allergens": "dairy"}, {"allergens": [None]}])
def test_bad_profile_never_safe(bad_profile):
    assert evaluate_dish({"ingredients": ["rice"], "dataStatus": "verified"}, bad_profile, RULES)["status"] == "UNAVAILABLE"


def test_no_forbidden_imports():
    """FR-ALG-08: the engine may use the standard library only (no LLM, no network)."""
    tree = ast.parse((Path(__file__).resolve().parents[1] / "app/guardian/engine.py").read_text(encoding="utf-8"))
    mods = {n.module.split(".")[0] if isinstance(n, ast.ImportFrom) else a.name.split(".")[0]
            for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in (n.names if isinstance(n, ast.Import) else [n])}
    assert mods <= {"__future__", "json", "re", "pathlib"}, mods


def test_deterministic():
    d = {"ingredients": ["flour", "milk", "egg"], "dataStatus": "verified"}
    p = {"allergens": ["eggs", "dairy", "gluten"]}
    assert evaluate_dish(d, p, RULES) == evaluate_dish(d, p, RULES)


@pytest.mark.parametrize(
    "bad_traces",
    [
        [{"allergenId": {"id": "dairy"}, "flag": "shared_fryer"}],
        [{"allergenId": "dairy", "flag": ["shared_fryer"]}],
        [{"allergenId": "unknown", "flag": 123}, "not-a-dict"],
    ],
)
def test_unhashable_or_malformed_traces_fail_closed(bad_traces):
    r = evaluate_dish({"ingredients": ["rice"], "dataStatus": "verified", "traces": bad_traces},
                      {"allergens": ["dairy"]}, RULES)
    assert r["status"] == "UNAVAILABLE"
    assert "invalid_dish_data" in r["reasons"]
