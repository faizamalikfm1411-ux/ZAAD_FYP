"""S4-KF-24: Tests for the dataset-agnostic Guardian regression harness.

Exercises:
  1. Harness self-checks (failure detection, missing dish detection, strict non-mutation).
  2. Synthetic schema-compatible fixtures covering SAFE, CAUTION, DANGER, UNAVAILABLE,
     English hidden/direct names, and Urdu punctuation + ZWNJ matching.
  3. Existing K1-K5 draft dataset (backend/data/dishes_k1_k5.json) as an arbitrary input
     dataset (explicitly NOT assumed to be the final company/AR menu).
"""
from __future__ import annotations

import copy
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from app.guardian import load_default_rules

from .guardian_regression_harness import (
    GuardianScenario,
    _invariant_violation,
    assert_scenarios_pass,
    assert_unavailable_checks_pass,
    load_dish_dataset,
    run_scenarios,
    run_unavailable_checks,
)

RULES = load_default_rules()
NOW = datetime(2026, 12, 3, 8, 0, tzinfo=timezone.utc)
K1_K5_PATH = Path(__file__).resolve().parents[1] / "data" / "dishes_k1_k5.json"


def _synthetic_dish(
    dish_id: str,
    name_en: str,
    name_ur: str,
    ingredients: list[str],
    allergen_ids: list[str],
    trace_flags: list[str],
    category: str = "Pakistani Food",
) -> dict:
    return {
        "id": dish_id,
        "name": {"en": name_en, "ur": name_ur},
        "description": {"en": f"Synthetic test fixture for {name_en}.", "ur": f"{name_ur} کے لیے مصنوعی ٹیسٹ ڈش۔"},
        "ingredients": ingredients,
        "allergen_ids": allergen_ids,
        "trace_flags": trace_flags,
        "nutrition": {"calories_kcal": 300.0, "protein_g": 12.0, "carbs_g": 45.0, "fat_g": 8.0, "sugar_g": 2.0},
        "category": category,
        "thumbnail_url": "",
        "poster_url": "",
        "glb_url": "",
        "updated_at": NOW.isoformat(),
    }


SYNTHETIC_DISHES = [
    _synthetic_dish(
        "syn-plain-rice",
        "Plain Steamed Rice",
        "سادہ چاول",
        ingredients=["basmati rice", "water", "salt"],
        allergen_ids=[],
        trace_flags=[],
    ),
    _synthetic_dish(
        "syn-traced-fries",
        "Spiced Potato Fries",
        "مصالحہ فرائز",
        ingredients=["potato", "salt", "cumin"],
        allergen_ids=[],
        trace_flags=["shared_fryer"],
        category="Fast Food",
    ),
    _synthetic_dish(
        "syn-english-hidden",
        "Coastal Prawn Soy Rice",
        "جھینگا سویا چاول",
        ingredients=["rice", "ghee", "prawns", "soybean oil"],
        allergen_ids=["dairy", "shellfish", "soy"],
        trace_flags=["shared_kitchen"],
    ),
    _synthetic_dish(
        "syn-urdu-zwnj",
        "Urdu Peanut Crab Flatbread",
        "مونگ پھلی کیکڑا روٹی",
        ingredients=["آٹا، مکھن", "مونگ\u200cپھلی", "کیکڑا"],
        allergen_ids=["gluten", "dairy", "nuts", "shellfish"],
        trace_flags=[],
    ),
    # Dedicated ingredient-only fixtures (allergen_ids=[]) so declared_tag cannot mask matcher regressions
    _synthetic_dish(
        "syn-english-ingredient-only",
        "Ingredient-Only Prawn Soy Rice",
        "صرف اجزا جھینگا سویا چاول",
        ingredients=["rice", "ghee", "prawns", "soybean oil"],
        allergen_ids=[],
        trace_flags=["shared_kitchen"],
    ),
    _synthetic_dish(
        "syn-urdu-zwnj-ingredient-only",
        "Ingredient-Only Urdu Peanut Crab",
        "صرف اجزا مونگ پھلی کیکڑا",
        ingredients=["آٹا، مکھن", "مونگ\u200cپھلی", "کیکڑا"],
        allergen_ids=[],
        trace_flags=[],
    ),
]


# ---- 1. Harness self-checks (proves non-tautological failure detection & non-mutation) ----
@pytest.mark.parametrize("status,bad_result,expected_fragment", [
    ("SAFE", {"blocked": True, "requiresStaffConfirmation": False, "matches": [], "traces": [], "reasons": []}, "blocked=False"),
    ("SAFE", {"blocked": False, "requiresStaffConfirmation": False, "matches": [], "traces": [], "reasons": ["stale_data"]}, "empty matches/traces/reasons"),
    ("CAUTION", {"blocked": True, "requiresStaffConfirmation": True, "matches": [], "traces": [{"allergenId": "dairy", "flag": "shared_kitchen"}], "reasons": []}, "blocked=False"),
    ("CAUTION", {"blocked": False, "requiresStaffConfirmation": True, "matches": [], "traces": [], "reasons": []}, "non-empty traces"),
    ("DANGER", {"blocked": True, "requiresStaffConfirmation": True, "matches": [{"allergenId": "dairy", "term": "ghee", "ingredient": "ghee"}], "traces": [], "reasons": []}, "requiresStaffConfirmation=False"),
    ("DANGER", {"blocked": True, "requiresStaffConfirmation": False, "matches": [], "traces": [], "reasons": []}, "at least one allergen match"),
    ("UNAVAILABLE", {"blocked": True, "requiresStaffConfirmation": True, "matches": [], "traces": [], "reasons": ["stale_data"]}, "blocked=False"),
    ("UNAVAILABLE", {"blocked": False, "requiresStaffConfirmation": True, "matches": [{"allergenId": "dairy", "term": "ghee", "ingredient": "ghee"}], "traces": [], "reasons": ["stale_data"]}, "empty matches and non-empty reasons"),
])
def test_invariant_violation_detects_bad_flags_and_inconsistent_payloads(status, bad_result, expected_fragment):
    err = _invariant_violation(status, bad_result)
    assert err is not None and expected_fragment in err


def test_load_dish_dataset_rejects_non_dict_record_before_schema_validation(tmp_path):
    bad_file = tmp_path / "non_dict.json"
    bad_file.write_text(json.dumps(["not-a-dict"]), encoding="utf-8")
    with pytest.raises(ValueError, match="Record at index 0 .* is not a JSON object"):
        load_dish_dataset(bad_file)


def test_harness_detects_missing_expected_ingredient_term():
    wrong_term = [
        GuardianScenario(
            dish_id="syn-english-ingredient-only",
            profile_name="dairy_wrong_term",
            profile_allergens=("dairy",),
            expected_status="DANGER",
            expected_ingredient_terms=("milk",),  # dish contains ghee, not milk
        )
    ]
    failures = run_scenarios(SYNTHETIC_DISHES, wrong_term, rules=RULES, now=NOW)
    assert len(failures) == 1
    assert "missing expected ingredient match terms ['milk']" in failures[0].detail
def test_harness_detects_incorrect_expected_status_with_clear_diagnostics():
    wrong = [
        GuardianScenario(
            dish_id="syn-english-hidden",
            profile_name="dairy_allergic",
            profile_allergens=("dairy",),
            expected_status="SAFE",  # intentionally wrong: ghee -> dairy DANGER
            label="deliberate mismatch check",
        )
    ]
    failures = run_scenarios(SYNTHETIC_DISHES, wrong, rules=RULES, now=NOW)
    assert len(failures) == 1
    msg = failures[0].format()
    assert "syn-english-hidden" in msg
    assert "dairy_allergic" in msg
    assert "expected='SAFE'" in msg
    assert "actual='DANGER'" in msg

    with pytest.raises(AssertionError, match="syn-english-hidden"):
        assert_scenarios_pass(SYNTHETIC_DISHES, wrong, rules=RULES, now=NOW)


def test_harness_flags_unknown_dish_id_instead_of_passing():
    failures = run_scenarios(
        SYNTHETIC_DISHES,
        [GuardianScenario("nonexistent-dish", "empty", (), "SAFE")],
        rules=RULES,
        now=NOW,
    )
    assert len(failures) == 1
    assert failures[0].actual_status == "<missing_dish>"


def test_harness_never_mutates_caller_dish_records():
    dishes = copy.deepcopy(SYNTHETIC_DISHES)
    snapshot = copy.deepcopy(dishes)
    scenarios = [
        GuardianScenario("syn-plain-rice", "empty", (), "SAFE"),
        GuardianScenario("syn-traced-fries", "gluten_allergic", ("gluten",), "CAUTION"),
        GuardianScenario("syn-english-hidden", "shellfish_allergic", ("shellfish",), "DANGER"),
    ]
    assert run_scenarios(dishes, scenarios, rules=RULES, now=NOW) == []
    assert run_unavailable_checks(dishes, profile_allergens=(), rules=RULES, now=NOW) == []
    assert dishes == snapshot


# ---- 2. Synthetic fixtures: SAFE, CAUTION, DANGER (EN + UR + ZWNJ) ----
def test_synthetic_fixtures_explicit_safe_caution_danger_matrix():
    scenarios = [
        # SAFE (trace-free dish stays SAFE even for allergic users)
        GuardianScenario("syn-plain-rice", "empty", (), "SAFE"),
        GuardianScenario("syn-plain-rice", "dairy_and_nuts", ("dairy", "nuts"), "SAFE"),
        # Traced dish: SAFE for zero-allergen user, CAUTION for allergic user
        GuardianScenario("syn-traced-fries", "empty", (), "SAFE"),
        GuardianScenario("syn-traced-fries", "gluten_allergic", ("gluten",), "CAUTION"),
        # English hidden/direct names: DANGER for matching allergens, CAUTION for unrelated, SAFE for empty
        GuardianScenario("syn-english-hidden", "empty", (), "SAFE"),
        GuardianScenario("syn-english-hidden", "dairy_via_ghee", ("dairy",), "DANGER"),
        GuardianScenario("syn-english-hidden", "shellfish_via_prawns", ("shellfish",), "DANGER"),
        GuardianScenario("syn-english-hidden", "soy_via_soybean", ("soy",), "DANGER"),
        GuardianScenario("syn-english-hidden", "sesame_trace_caution", ("sesame",), "CAUTION"),
        # Urdu punctuation (،), Urdu ZWNJ (\u200c), and Urdu crab (کیکڑا) with declared tags
        GuardianScenario("syn-urdu-zwnj", "empty", (), "SAFE"),
        GuardianScenario("syn-urdu-zwnj", "gluten_urdu_comma", ("gluten",), "DANGER"),
        GuardianScenario("syn-urdu-zwnj", "dairy_urdu_butter", ("dairy",), "DANGER"),
        GuardianScenario("syn-urdu-zwnj", "nuts_urdu_zwnj", ("nuts",), "DANGER"),
        GuardianScenario("syn-urdu-zwnj", "shellfish_urdu_crab", ("shellfish",), "DANGER"),
        GuardianScenario("syn-urdu-zwnj", "mustard_unrelated_no_trace", ("mustard",), "SAFE"),
    ]
    assert_scenarios_pass(SYNTHETIC_DISHES, scenarios, rules=RULES, now=NOW)


def test_synthetic_ingredient_only_fixtures_prove_ingredient_matching_without_declared_tags():
    """allergen_ids=[] guarantees DANGER can only come from ingredient matching, never declared_tag."""
    scenarios = [
        # English hidden/direct ingredient matching only
        GuardianScenario("syn-english-ingredient-only", "empty", (), "SAFE"),
        GuardianScenario("syn-english-ingredient-only", "dairy_via_ghee", ("dairy",), "DANGER", expected_ingredient_terms=("ghee",)),
        GuardianScenario("syn-english-ingredient-only", "shellfish_via_prawns", ("shellfish",), "DANGER", expected_ingredient_terms=("prawn",)),
        GuardianScenario("syn-english-ingredient-only", "soy_via_soybean", ("soy",), "DANGER", expected_ingredient_terms=("soybean",)),
        GuardianScenario("syn-english-ingredient-only", "sesame_trace_caution", ("sesame",), "CAUTION"),
        # Urdu punctuation, ZWNJ, and crab ingredient matching only
        GuardianScenario("syn-urdu-zwnj-ingredient-only", "empty", (), "SAFE"),
        GuardianScenario("syn-urdu-zwnj-ingredient-only", "gluten_urdu_comma", ("gluten",), "DANGER", expected_ingredient_terms=("آٹا",)),
        GuardianScenario("syn-urdu-zwnj-ingredient-only", "dairy_urdu_butter", ("dairy",), "DANGER", expected_ingredient_terms=("مکھن",)),
        GuardianScenario("syn-urdu-zwnj-ingredient-only", "nuts_urdu_zwnj", ("nuts",), "DANGER", expected_ingredient_terms=("مونگ پھلی",)),
        GuardianScenario("syn-urdu-zwnj-ingredient-only", "shellfish_urdu_crab", ("shellfish",), "DANGER", expected_ingredient_terms=("کیکڑا",)),
        GuardianScenario("syn-urdu-zwnj-ingredient-only", "mustard_unrelated_no_trace", ("mustard",), "SAFE"),
    ]
    assert_scenarios_pass(SYNTHETIC_DISHES, scenarios, rules=RULES, now=NOW)


def test_synthetic_fixtures_fail_closed_unavailable_checks():
    # Kept distinct from ordinary allergen-risk scenarios; verified with empty and allergic profiles
    assert_unavailable_checks_pass(SYNTHETIC_DISHES, profile_allergens=(), rules=RULES, now=NOW)
    assert_unavailable_checks_pass(SYNTHETIC_DISHES, profile_allergens=("mustard",), rules=RULES, now=NOW)


# ---- 3. Existing K1-K5 draft dataset (reusable harness verification; NOT final AR menu) ----
def test_k1_to_k5_draft_dataset_explicit_three_state_regression():
    k1_k5 = load_dish_dataset(K1_K5_PATH)
    snapshot = copy.deepcopy(k1_k5)

    scenarios = [
        # K4 Prawn Masala: shellfish + shared_utensils
        GuardianScenario("k4-prawn-masala", "empty", (), "SAFE"),
        GuardianScenario("k4-prawn-masala", "shellfish", ("shellfish",), "DANGER"),
        GuardianScenario("k4-prawn-masala", "sesame_unrelated_trace", ("sesame",), "CAUTION"),
        # K5 Chocolate Brownie: dairy, eggs, gluten, nuts, soy + may_contain_traces
        GuardianScenario("k5-chocolate-brownie", "empty", (), "SAFE"),
        GuardianScenario("k5-chocolate-brownie", "dairy", ("dairy",), "DANGER"),
        GuardianScenario("k5-chocolate-brownie", "eggs", ("eggs",), "DANGER"),
        GuardianScenario("k5-chocolate-brownie", "gluten", ("gluten",), "DANGER"),
        GuardianScenario("k5-chocolate-brownie", "nuts", ("nuts",), "DANGER"),
        GuardianScenario("k5-chocolate-brownie", "soy", ("soy",), "DANGER"),
        GuardianScenario("k5-chocolate-brownie", "sesame_unrelated_trace", ("sesame",), "CAUTION"),
        # K1 Ras Malai: dairy, nuts + shared_kitchen
        GuardianScenario("k1-ras-malai", "empty", (), "SAFE"),
        GuardianScenario("k1-ras-malai", "dairy", ("dairy",), "DANGER"),
        GuardianScenario("k1-ras-malai", "nuts", ("nuts",), "DANGER"),
        GuardianScenario("k1-ras-malai", "sesame_unrelated_trace", ("sesame",), "CAUTION"),
        # K2 Chicken Tikka: dairy + shared_kitchen
        GuardianScenario("k2-chicken-tikka", "empty", (), "SAFE"),
        GuardianScenario("k2-chicken-tikka", "dairy", ("dairy",), "DANGER"),
        GuardianScenario("k2-chicken-tikka", "sesame_unrelated_trace", ("sesame",), "CAUTION"),
        # K3 Fish Fry: fish, gluten, mustard + shared_fryer
        GuardianScenario("k3-fish-fry", "empty", (), "SAFE"),
        GuardianScenario("k3-fish-fry", "fish", ("fish",), "DANGER"),
        GuardianScenario("k3-fish-fry", "gluten", ("gluten",), "DANGER"),
        GuardianScenario("k3-fish-fry", "mustard", ("mustard",), "DANGER"),
        GuardianScenario("k3-fish-fry", "sesame_unrelated_trace", ("sesame",), "CAUTION"),
    ]
    assert_scenarios_pass(k1_k5, scenarios, rules=RULES, now=NOW)
    assert k1_k5 == snapshot


def test_k1_to_k5_draft_dataset_fail_closed_unavailable_checks():
    k1_k5 = load_dish_dataset(K1_K5_PATH)
    snapshot = copy.deepcopy(k1_k5)
    assert_unavailable_checks_pass(k1_k5, profile_allergens=(), rules=RULES, now=NOW)
    assert k1_k5 == snapshot
