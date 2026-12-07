"""S4-KF-24: Reusable, dataset-agnostic Allergy Guardian regression harness.

Validates explicit expected Guardian outcomes (SAFE, CAUTION, DANGER, UNAVAILABLE)
across any collection of production `Dish`-schema records using the production
`deps.dish_to_engine` and `app.api.allergy.guardian_result` path.

Design rules:
  - Never duplicates or re-implements Guardian matching logic.
  - Never mutates caller dish records or leaks state between scenarios.
  - Expected outcomes must be supplied explicitly (never inferred from engine output).
  - Keeps missing/stale-data UNAVAILABLE checks distinct from ordinary allergen scenarios.
"""
from __future__ import annotations

import copy
import json
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from app.api import deps
from app.api.allergy import guardian_result
from app.guardian import load_default_rules
from app.schemas import Dish


@dataclass(frozen=True)
class GuardianScenario:
    """One explicit dish + profile expectation for SAFE, CAUTION, DANGER, or UNAVAILABLE."""

    dish_id: str
    profile_name: str
    profile_allergens: tuple[str, ...]
    expected_status: str
    expected_reasons: tuple[str, ...] = ()
    expected_ingredient_terms: tuple[str, ...] = ()
    label: str = ""


@dataclass(frozen=True)
class RegressionFailure:
    """Structured mismatch produced when actual Guardian output differs from expectation."""

    dish_id: str
    profile_name: str
    expected_status: str
    actual_status: str
    detail: str

    def format(self) -> str:
        return (
            f"dish={self.dish_id!r} profile={self.profile_name!r}: "
            f"expected={self.expected_status!r} actual={self.actual_status!r} ({self.detail})"
        )


def load_dish_dataset(path: Path) -> list[dict[str, Any]]:
    """Load and validate a JSON list of schema-compatible Dish records without modifying the file."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError(f"Expected a JSON list of dish records in {path}")
    for idx, item in enumerate(raw):
        if not isinstance(item, dict):
            raise ValueError(f"Record at index {idx} in {path} is not a JSON object")
        Dish.model_validate(item)
    return raw


def to_engine_dish(record: Dish | dict[str, Any]) -> dict[str, Any]:
    """Validate a Dish model or raw dict against app.schemas.Dish and map via deps.dish_to_engine."""
    model = record if isinstance(record, Dish) else Dish.model_validate(copy.deepcopy(record))
    return deps.dish_to_engine(model)


def _index_dishes(dishes: Iterable[Dish | dict[str, Any]]) -> dict[str, dict[str, Any]]:
    indexed: dict[str, dict[str, Any]] = {}
    for raw in dishes:
        engine_dish = to_engine_dish(raw)
        dish_id = engine_dish["id"]
        if dish_id in indexed:
            raise ValueError(f"Duplicate dish id in regression dataset: {dish_id!r}")
        indexed[dish_id] = engine_dish
    return indexed


def _invariant_violation(status: str, result: dict[str, Any]) -> str | None:
    blocked = result.get("blocked")
    staff = result.get("requiresStaffConfirmation")
    matches = result.get("matches") or []
    traces = result.get("traces") or []
    reasons = result.get("reasons") or []

    if status == "SAFE":
        if blocked is not False or staff is not False:
            return f"SAFE must set blocked=False and requiresStaffConfirmation=False, got blocked={blocked!r} staff={staff!r}"
        if matches or traces or reasons:
            return f"SAFE must have empty matches/traces/reasons, got matches={matches!r} traces={traces!r} reasons={reasons!r}"
    elif status == "CAUTION":
        if blocked is not False or staff is not True:
            return f"CAUTION must set blocked=False and requiresStaffConfirmation=True, got blocked={blocked!r} staff={staff!r}"
        if matches or not traces:
            return f"CAUTION must have empty matches and non-empty traces, got matches={matches!r} traces={traces!r}"
    elif status == "DANGER":
        if blocked is not True or staff is not False:
            return f"DANGER must set blocked=True and requiresStaffConfirmation=False, got blocked={blocked!r} staff={staff!r}"
        if not matches:
            return "DANGER must include at least one allergen match"
    elif status == "UNAVAILABLE":
        if blocked is not False or staff is not True:
            return f"UNAVAILABLE must set blocked=False and requiresStaffConfirmation=True, got blocked={blocked!r} staff={staff!r}"
        if matches or not reasons:
            return f"UNAVAILABLE must have empty matches and non-empty reasons, got matches={matches!r} reasons={reasons!r}"
    return None


def run_scenarios(
    dishes: Iterable[Dish | dict[str, Any]],
    scenarios: Iterable[GuardianScenario],
    *,
    rules: dict[str, Any] | None = None,
    now: datetime | None = None,
) -> list[RegressionFailure]:
    """Run explicit Guardian scenarios against an arbitrary dish dataset. Returns all failures."""
    active_rules = rules or load_default_rules()
    check_now = now or datetime.now(timezone.utc)
    by_id = _index_dishes(dishes)
    failures: list[RegressionFailure] = []

    for sc in scenarios:
        base_dish = by_id.get(sc.dish_id)
        if base_dish is None:
            failures.append(
                RegressionFailure(
                    dish_id=sc.dish_id,
                    profile_name=sc.profile_name,
                    expected_status=sc.expected_status,
                    actual_status="<missing_dish>",
                    detail="dish_id not found in supplied dataset",
                )
            )
            continue

        # Deep-copy per scenario to guarantee strict isolation
        dish_copy = copy.deepcopy(base_dish)
        profile = {"allergens": list(sc.profile_allergens)}
        actual = guardian_result(dish_copy, profile, active_rules, check_now)
        actual_status = actual["status"]

        if actual_status != sc.expected_status:
            failures.append(
                RegressionFailure(
                    dish_id=sc.dish_id,
                    profile_name=sc.profile_name,
                    expected_status=sc.expected_status,
                    actual_status=actual_status,
                    detail=(
                        f"profile_allergens={list(sc.profile_allergens)} "
                        f"matches={actual['matches']} traces={actual['traces']} reasons={actual['reasons']}"
                        + (f" label={sc.label!r}" if sc.label else "")
                    ),
                )
            )
            continue

        inv_err = _invariant_violation(actual_status, actual)
        if inv_err:
            failures.append(
                RegressionFailure(
                    dish_id=sc.dish_id,
                    profile_name=sc.profile_name,
                    expected_status=sc.expected_status,
                    actual_status=actual_status,
                    detail=inv_err,
                )
            )
            continue

        missing_reasons = sorted(set(sc.expected_reasons) - set(actual["reasons"]))
        if missing_reasons:
            failures.append(
                RegressionFailure(
                    dish_id=sc.dish_id,
                    profile_name=sc.profile_name,
                    expected_status=sc.expected_status,
                    actual_status=actual_status,
                    detail=f"missing expected reasons {missing_reasons}; actual reasons={actual['reasons']}",
                )
            )
            continue

        if sc.expected_ingredient_terms:
            matched_ing_terms = {
                m["term"] for m in actual["matches"]
                if m.get("term") != "declared_tag" and m.get("ingredient")
            }
            missing_terms = sorted(set(sc.expected_ingredient_terms) - matched_ing_terms)
            if missing_terms:
                failures.append(
                    RegressionFailure(
                        dish_id=sc.dish_id,
                        profile_name=sc.profile_name,
                        expected_status=sc.expected_status,
                        actual_status=actual_status,
                        detail=(
                            f"missing expected ingredient match terms {missing_terms}; "
                            f"actual ingredient terms={sorted(matched_ing_terms)}"
                        ),
                    )
                )

    return failures


def run_unavailable_checks(
    dishes: Iterable[Dish | dict[str, Any]],
    *,
    profile_allergens: tuple[str, ...] = (),
    rules: dict[str, Any] | None = None,
    now: datetime | None = None,
) -> list[RegressionFailure]:
    """Verify fail-closed UNAVAILABLE handling for missing ingredients, missing updated_at, and stale updated_at.

    Runs on deep copies of each dish so caller records are never mutated.
    Note: `profile_allergens` should not overlap any dish's declared `allergen_ids` or `ingredients`,
    because the production Guardian prioritizes DANGER over UNAVAILABLE when a confirmed match exists.
    """
    active_rules = rules or load_default_rules()
    check_now = now or datetime.now(timezone.utc)
    by_id = _index_dishes(dishes)
    stale_ts = (check_now - timedelta(days=deps.DISH_MAX_AGE_DAYS + 5)).isoformat()
    profile = {"allergens": list(profile_allergens)}
    failures: list[RegressionFailure] = []

    degradations = (
        ("missing_ingredients", lambda d: d.update({"ingredients": []}), "missing_ingredients"),
        ("missing_updated_at", lambda d: d.pop("updatedAt", None), "unverified_data"),
        ("stale_updated_at", lambda d: d.update({"updatedAt": stale_ts}), "stale_data"),
    )

    for dish_id, base_dish in by_id.items():
        for name, mutate, expected_reason in degradations:
            degraded = copy.deepcopy(base_dish)
            mutate(degraded)
            actual = guardian_result(degraded, profile, active_rules, check_now)
            if actual["status"] != "UNAVAILABLE" or expected_reason not in actual["reasons"]:
                failures.append(
                    RegressionFailure(
                        dish_id=dish_id,
                        profile_name=f"{name}(allergens={list(profile_allergens)})",
                        expected_status="UNAVAILABLE",
                        actual_status=actual["status"],
                        detail=f"expected reason {expected_reason!r}, got reasons={actual['reasons']}",
                    )
                )
            else:
                inv_err = _invariant_violation("UNAVAILABLE", actual)
                if inv_err:
                    failures.append(
                        RegressionFailure(
                            dish_id=dish_id,
                            profile_name=f"{name}(allergens={list(profile_allergens)})",
                            expected_status="UNAVAILABLE",
                            actual_status=actual["status"],
                            detail=inv_err,
                        )
                    )

    return failures


def assert_scenarios_pass(
    dishes: Iterable[Dish | dict[str, Any]],
    scenarios: Iterable[GuardianScenario],
    *,
    rules: dict[str, Any] | None = None,
    now: datetime | None = None,
) -> None:
    failures = run_scenarios(dishes, scenarios, rules=rules, now=now)
    if failures:
        lines = "\n".join(f"  - {f.format()}" for f in failures)
        raise AssertionError(f"Guardian regression failed ({len(failures)} mismatch(es)):\n{lines}")


def assert_unavailable_checks_pass(
    dishes: Iterable[Dish | dict[str, Any]],
    *,
    profile_allergens: tuple[str, ...] = (),
    rules: dict[str, Any] | None = None,
    now: datetime | None = None,
) -> None:
    failures = run_unavailable_checks(dishes, profile_allergens=profile_allergens, rules=rules, now=now)
    if failures:
        lines = "\n".join(f"  - {f.format()}" for f in failures)
        raise AssertionError(f"Guardian UNAVAILABLE checks failed ({len(failures)} mismatch(es)):\n{lines}")
