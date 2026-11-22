import ast
from pathlib import Path

import pytest

from app.health import (IntakeError, confirm_consumed, evaluate_dish_budget, new_session, undo_consumed)
from app.health.calorie import consumed_total, remaining

D = lambda id="d1", cal=500, **kw: {"id": id, "calories": cal, **kw}


def test_goal_is_mandatory_no_default():
    for bad in (None, 0, -5, "2000", True, float("nan"), float("inf")):
        with pytest.raises(IntakeError):
            new_session(bad, "maintenance")


def test_unknown_diet_type_rejected():
    with pytest.raises(IntakeError):
        new_session(2000, "halal")


def test_viewing_never_changes_intake():
    s = new_session(2000, "maintenance")
    before = repr(s)
    evaluate_dish_budget(s, D())
    assert repr(s) == before and consumed_total(s) == 0


def test_fits_and_over_budget():
    s = new_session(1000, "maintenance")
    assert evaluate_dish_budget(s, D(cal=1000))["status"] == "FITS"      # exactly on budget fits
    r = evaluate_dish_budget(s, D(cal=1001))
    assert r["status"] == "OVER_BUDGET" and r["remainingAfter"] == -1


def test_budget_uses_confirmed_only():
    s = new_session(1000, "maintenance")
    s, _ = confirm_consumed(s, D(cal=600), "c1")
    assert remaining(s) == 400
    assert evaluate_dish_budget(s, D(cal=401))["status"] == "OVER_BUDGET"
    assert evaluate_dish_budget(s, D(cal=400))["status"] == "FITS"


@pytest.mark.parametrize("bad", [None, {}, {"calories": None}, {"calories": "500"}, {"calories": -1}, {"calories": float("nan")}])
def test_missing_nutrition_never_fits(bad):
    r = evaluate_dish_budget(new_session(2000, "maintenance"), bad)
    assert r["status"] == "UNAVAILABLE" and r["reason"] == "missing_nutrition"


def test_confirm_is_idempotent():
    s = new_session(2000, "maintenance")
    s1, a1 = confirm_consumed(s, D(cal=500), "c1")
    s2, a2 = confirm_consumed(s1, D(cal=500), "c1")
    assert (a1, a2) == (True, False) and consumed_total(s2) == 500 and len(s2["consumed"]) == 1


def test_two_different_confirmations_both_count():
    s = new_session(2000, "maintenance")
    s, _ = confirm_consumed(s, D(cal=500), "c1")
    s, _ = confirm_consumed(s, D(cal=500), "c2")
    assert consumed_total(s) == 1000


def test_confirm_does_not_mutate_input():
    s = new_session(2000, "maintenance")
    confirm_consumed(s, D(), "c1")
    assert s["consumed"] == []


def test_undo_and_idempotent_undo():
    s = new_session(2000, "maintenance")
    s, _ = confirm_consumed(s, D(cal=500), "c1")
    s, a = undo_consumed(s, "c1")
    s, b = undo_consumed(s, "c1")
    assert (a, b) == (True, False) and consumed_total(s) == 0


def test_undo_unknown_id_noop():
    s = new_session(2000, "maintenance")
    assert undo_consumed(s, "nope") == (s, False)


def test_confirm_over_budget_allowed_and_remaining_negative():
    s = new_session(500, "weight_loss")
    s, ok = confirm_consumed(s, D(cal=800), "c1")
    assert ok and remaining(s) == -300


@pytest.mark.parametrize("cid", [None, "", "  ", 5])
def test_confirm_needs_id(cid):
    with pytest.raises(IntakeError):
        confirm_consumed(new_session(2000, "maintenance"), D(), cid)


@pytest.mark.parametrize("dish", [None, {"calories": 5}, {"id": "x"}, {"id": "x", "calories": -3}])
def test_confirm_needs_valid_dish(dish):
    with pytest.raises(IntakeError):
        confirm_consumed(new_session(2000, "maintenance"), dish, "c1")


@pytest.mark.parametrize("diet,dish,flag", [
    ("weight_loss", D(cal=700), "high_calorie"),
    ("weight_loss", D(cal=300, fat=35), "high_fat"),
    ("muscle_gain", D(cal=300, protein=10), "low_protein"),
    ("diabetic_friendly", D(cal=300, sugar=25), "high_sugar"),
    ("diabetic_friendly", D(cal=300, carbs=80), "high_carb"),
    ("heart_healthy", D(cal=300, saturatedFat=12), "high_saturated_fat"),
    ("heart_healthy", D(cal=300, ingredients=["Ghee", "rice"]), "heavy_ghee"),
])
def test_diet_flags(diet, dish, flag):
    assert flag in evaluate_dish_budget(new_session(5000, diet), dish)["flags"]


def test_no_flags_when_fine_or_maintenance():
    assert evaluate_dish_budget(new_session(5000, "maintenance"), D(cal=1500, sugar=90))["flags"] == []
    assert evaluate_dish_budget(new_session(5000, "weight_loss"), D(cal=300, fat=5))["flags"] == []
    assert evaluate_dish_budget(new_session(5000, "muscle_gain"), D(cal=300, protein=30))["flags"] == []


def test_stdlib_only():
    tree = ast.parse((Path(__file__).resolve().parents[1] / "app/health/calorie.py").read_text(encoding="utf-8"))
    mods = {(n.module if isinstance(n, ast.ImportFrom) else a.name).split(".")[0]
            for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in (n.names if isinstance(n, ast.Import) else [n])}
    assert mods <= {"__future__", "math", "copy"}, mods
