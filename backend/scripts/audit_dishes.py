"""S3-KF-15: Reusable read-only allergen & schema audit for ZAAD dish datasets.

Checks dish records against:
  - backend/app/schemas.py (`Dish`)
  - shared/rules/safety-rules.json (v0.5.0, Appendix C canonical IDs, hidden names, trace flags)
  - backend/app/guardian/engine.py (`evaluate_dish`)
  - backend/app/api/deps.py (`data_status`, `DISH_MAX_AGE_DAYS = 30`)

Design rules:
  - Read-only: never modifies or auto-corrects dish records.
  - Reports declared-only allergens, ingredient-detected allergens, and trace flags separately.
  - Distinguishes structural/Guardian checks from actual restaurant/USDA verification.
  - Standard library + existing backend imports only (no new dependencies).

Usage:
  python backend/scripts/audit_dishes.py backend/data/dishes_k1_k5.json
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from pydantic import ValidationError

from app.api import deps
from app.guardian import evaluate_dish, load_default_rules
from app.schemas import Dish

VALID_CATEGORIES = frozenset({"Pakistani Food", "Fast Food", "Desserts"})
_URDU_LETTER_RE = re.compile(r"[\u0610-\u061A\u0620-\u065F\u066E-\u06D3\u06D5-\u06FF]")


def _finding(code: str, severity: str, category: str, detail: str) -> dict[str, str]:
    return {"code": code, "severity": severity, "category": category, "detail": detail}


def _norm_ing_list(raw: Any) -> tuple[list[str], list[dict[str, str]]]:
    findings: list[dict[str, str]] = []
    if not isinstance(raw, list) or len(raw) == 0:
        findings.append(_finding("missing_ingredients", "critical", "ingredients", "ingredients must be a non-empty list of strings"))
        return [], findings
    clean: list[str] = []
    seen: set[str] = set()
    for item in raw:
        if not isinstance(item, str) or not item.strip():
            findings.append(_finding("invalid_ingredient", "high", "ingredients", f"blank or non-string ingredient: {item!r}"))
            continue
        low = " ".join(item.strip().lower().split())
        if low in seen:
            findings.append(_finding("duplicate_ingredient", "low", "ingredients", f"duplicate ingredient entry: {item!r}"))
        seen.add(low)
        clean.append(item)
    return clean, findings


def audit_dish(record: Any, *, rules: dict | None = None, now: datetime | None = None) -> dict[str, Any]:
    """Audit one dish dictionary without mutating it. Returns structured findings and Guardian match details."""
    rules = rules or load_default_rules()
    now = now or datetime.now(timezone.utc)
    if not isinstance(record, dict):
        return {
            "id": "<invalid-record>",
            "nameEn": "",
            "nameUr": "",
            "schemaValid": False,
            "dataStatus": "unverified",
            "baselineVerdict": "UNAVAILABLE",
            "declaredAllergens": [],
            "ingredientMatchedAllergens": [],
            "matchedTerms": [],
            "traceFlags": [],
            "structurallyValid": False,
            "verificationStatus": "needs_fixes",
            "findings": [
                _finding(
                    "invalid_record_type",
                    "critical",
                    "schema",
                    f"expected a JSON object for dish record, got {type(record).__name__}",
                )
            ],
        }
    rec = copy.deepcopy(record)
    dish_id = str(rec.get("id") or "<missing-id>")

    valid_allergens = {a["id"] for a in rules["allergens"]}
    all_allergen_ids = [a["id"] for a in rules["allergens"]]
    valid_traces = set(rules["traceFlags"])
    findings: list[dict[str, str]] = []

    # 1. Schema validation against backend/app/schemas.py (Dish)
    schema_ok = True
    try:
        Dish.model_validate(rec)
    except ValidationError as exc:
        schema_ok = False
        for err in exc.errors():
            loc = ".".join(str(x) for x in err["loc"])
            findings.append(_finding("schema_error", "high", "schema", f"{loc}: {err['msg']}"))

    # 2. Category check (FR-MENU-05)
    cat = rec.get("category")
    if cat not in VALID_CATEGORIES:
        findings.append(_finding("invalid_category", "high", "schema", f"category {cat!r} not in {sorted(VALID_CATEGORIES)}"))

    # 3. English & Urdu localization checks (FR-MENU-20 / FR-ALG-11)
    name = rec.get("name")
    desc = rec.get("description")
    en_name = name.get("en", "") if isinstance(name, dict) else str(rec.get("nameEn") or "")
    ur_name = name.get("ur", "") if isinstance(name, dict) else str(rec.get("nameUr") or "")
    en_desc = desc.get("en", "") if isinstance(desc, dict) else str(rec.get("descriptionEn") or "")
    ur_desc = desc.get("ur", "") if isinstance(desc, dict) else str(rec.get("descriptionUr") or "")

    if not isinstance(en_name, str) or not en_name.strip():
        findings.append(_finding("missing_english_name", "high", "localization", "name.en is missing or blank"))
    if not isinstance(ur_name, str) or not ur_name.strip() or not _URDU_LETTER_RE.search(ur_name):
        findings.append(_finding("missing_urdu_name", "high", "localization", "name.ur is missing or has no Urdu script"))
    if not isinstance(en_desc, str) or not en_desc.strip():
        findings.append(_finding("missing_english_description", "medium", "localization", "description.en is missing or blank"))
    if not isinstance(ur_desc, str) or not ur_desc.strip() or not _URDU_LETTER_RE.search(ur_desc):
        findings.append(_finding("missing_urdu_description", "medium", "localization", "description.ur is missing or has no Urdu script"))

    # 4. Ingredients
    ingredients, ing_findings = _norm_ing_list(rec.get("ingredients"))
    findings.extend(ing_findings)

    # 5. Canonical allergen IDs
    raw_allergens = rec.get("allergen_ids")
    if raw_allergens is None and "allergens" in rec:
        raw_allergens = rec.get("allergens")
    declared_valid: set[str] = set()
    if not isinstance(raw_allergens, list):
        findings.append(_finding("invalid_allergen_ids_field", "critical", "allergens", "allergen_ids must be a list"))
    else:
        for aid in raw_allergens:
            if not isinstance(aid, str) or aid not in valid_allergens:
                findings.append(_finding("invalid_allergen_id", "critical", "allergens", f"non-canonical allergen id: {aid!r}"))
            else:
                declared_valid.add(aid)

    # 6. Canonical trace flags (reported separately from confirmed allergens)
    raw_traces = rec.get("trace_flags")
    valid_trace_list: list[str] = []
    if raw_traces is None:
        findings.append(_finding("missing_trace_flags_field", "medium", "traces", "trace_flags field is missing (use [] when confirmed none)"))
    elif not isinstance(raw_traces, list):
        findings.append(_finding("invalid_trace_flags_field", "high", "traces", "trace_flags must be a list"))
    else:
        for tf in raw_traces:
            if not isinstance(tf, str) or tf not in valid_traces:
                findings.append(_finding("invalid_trace_flag", "high", "traces", f"non-canonical trace flag: {tf!r}"))
            else:
                valid_trace_list.append(tf)
        if valid_trace_list:
            findings.append(_finding(
                "trace_flags_present",
                "info",
                "traces",
                f"flat trace_flags={valid_trace_list} produce CAUTION for any allergic user under app/api/allergy.py; verify with kitchen",
            ))

    # 7. Freshness / staleness (deps.data_status)
    updated_raw = rec.get("updated_at") if "updated_at" in rec else rec.get("updatedAt")
    d_status = deps.data_status({"updatedAt": updated_raw}, now)
    if d_status == "stale":
        findings.append(_finding("stale_data", "high", "freshness", f"updated_at={updated_raw!r} is older than {deps.DISH_MAX_AGE_DAYS} days"))
    elif d_status != "verified":
        findings.append(_finding("unverified_data", "high", "freshness", f"updated_at={updated_raw!r} is missing, invalid, or in the future"))

    # 8. Guardian ingredient-to-allergen matching (reported separately from declared tags)
    ing_only_dish = {"ingredients": ingredients, "allergens": [], "traces": [], "dataStatus": d_status}
    ing_eval = evaluate_dish(ing_only_dish, {"allergens": all_allergen_ids}, rules)
    ingredient_matched = sorted({m["allergenId"] for m in ing_eval["matches"]})
    matched_terms = sorted({(m["allergenId"], m["term"], m["ingredient"]) for m in ing_eval["matches"]})

    # Report ingredient-detected allergens missing from declarations (HIGH: potential safety under-declaration)
    for aid in sorted(set(ingredient_matched) - declared_valid):
        findings.append(_finding(
            "ingredient_not_declared",
            "high",
            "allergens",
            f"Guardian matched {aid!r} in ingredients, but {aid!r} is missing from allergen_ids",
        ))
    # Report declared allergens not matched in ingredients (MEDIUM: may indicate underspecified ingredient like 'bun' or compound sauce)
    for aid in sorted(declared_valid - set(ingredient_matched)):
        findings.append(_finding(
            "declared_not_in_ingredients",
            "medium",
            "allergens",
            f"allergen_ids declares {aid!r}, but no ingredient matched {aid!r} under safety-rules.json v{rules['rulesVersion']}; confirm ingredient wording",
        ))

    # Zero-allergen Guardian baseline check
    baseline_dish = {
        "ingredients": ingredients,
        "allergens": sorted(declared_valid),
        "traces": [],
        "dataStatus": d_status,
    }
    baseline_verdict = evaluate_dish(baseline_dish, {"allergens": []}, rules)["status"]

    # 9. Nutrition sanity & source-verification notice (schema checks != nutritional accuracy)
    nut = rec.get("nutrition")
    if isinstance(nut, dict):
        keys = ("calories_kcal", "protein_g", "carbs_g", "fat_g", "sugar_g")
        if all(isinstance(nut.get(k), (int, float)) and not isinstance(nut.get(k), bool) for k in keys):
            kcal, p, c, f, s = (float(nut[k]) for k in keys)
            if kcal <= 0:
                findings.append(_finding("non_positive_calories", "high", "nutrition", f"calories_kcal={kcal} must be positive"))
            if s > c:
                findings.append(_finding("sugar_exceeds_carbs", "medium", "nutrition", f"sugar_g={s} exceeds carbs_g={c}"))
            atwater = 4.0 * p + 4.0 * c + 9.0 * f
            if abs(kcal - atwater) > 20.0:
                findings.append(_finding("macro_calorie_mismatch", "medium", "nutrition", f"calories_kcal={kcal} differs from Atwater 4P+4C+9F={atwater:.1f}"))
    findings.append(_finding(
        "source_verification_required",
        "info",
        "verification",
        "Automated checks validate structure and Guardian rules only; restaurant recipe, serving size, and USDA/restaurant nutrition still require human sign-off.",
    ))

    has_blocking = any(f["severity"] in ("critical", "high") for f in findings)
    return {
        "id": dish_id,
        "nameEn": en_name,
        "nameUr": ur_name,
        "schemaValid": schema_ok,
        "dataStatus": d_status,
        "baselineVerdict": baseline_verdict,
        "declaredAllergens": sorted(declared_valid),
        "ingredientMatchedAllergens": ingredient_matched,
        "matchedTerms": [{"allergenId": a, "term": t, "ingredient": i} for a, t, i in matched_terms],
        "traceFlags": valid_trace_list,
        "structurallyValid": not has_blocking,
        "verificationStatus": "guardian_tested_only" if not has_blocking else "needs_fixes",
        "findings": findings,
    }


def audit_dataset(records: list[Any], *, rules: dict | None = None, now: datetime | None = None) -> dict[str, Any]:
    rules = rules or load_default_rules()
    now = now or datetime.now(timezone.utc)
    results = [audit_dish(r, rules=rules, now=now) for r in records]
    seen_ids: set[str] = set()
    duplicate_ids: list[str] = []
    for r in results:
        if r["id"] not in ("<missing-id>", "<invalid-record>") and r["id"] in seen_ids:
            duplicate_ids.append(r["id"])
        seen_ids.add(r["id"])
    blocking_count = sum(1 for r in results if not r["structurallyValid"]) + len(duplicate_ids)
    warning_count = sum(1 for r in results for f in r["findings"] if f["severity"] == "medium")
    pending_verification_count = sum(1 for r in results if r["verificationStatus"] == "guardian_tested_only")
    return {
        "rulesVersion": rules["rulesVersion"],
        "auditedAt": now.isoformat(),
        "total": len(results),
        "structurallyValidCount": sum(1 for r in results if r["structurallyValid"]),
        "blockingCount": blocking_count,
        "warningCount": warning_count,
        "pendingSourceVerificationCount": pending_verification_count,
        "duplicateIds": sorted(set(duplicate_ids)),
        "dishes": results,
    }


def main(argv: list[str] | None = None) -> int:
    """CLI entry point. Exit codes: 0 = no blocking errors (or no warnings with --strict), 1 = audit failures, 2 = input/file errors."""
    parser = argparse.ArgumentParser(description="Read-only ZAAD dish allergen & schema audit (S3-KF-15).")
    parser.add_argument("path", type=Path, help="Path to JSON file containing a list of dish records.")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Print full JSON report.")
    parser.add_argument("--strict", action="store_true", help="Exit with code 1 if any medium-severity warnings are present.")
    args = parser.parse_args(argv)

    try:
        raw_text = args.path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        print(f"ERROR: could not read {args.path}: {exc}", file=sys.stderr)
        return 2
    try:
        records = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        print(f"ERROR: malformed JSON in {args.path}: {exc.msg} (line {exc.lineno}, column {exc.colno})", file=sys.stderr)
        return 2
    if not isinstance(records, list):
        print("ERROR: expected a JSON list of dish records", file=sys.stderr)
        return 2

    report = audit_dataset(records)
    if args.as_json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(
            f"ZAAD Dish Audit | rulesVersion={report['rulesVersion']} | total={report['total']} | "
            f"structurally_valid={report['structurallyValidCount']}/{report['total']} | "
            f"blocking={report['blockingCount']} | warnings={report['warningCount']}"
        )
        if report["duplicateIds"]:
            print(f"DUPLICATE IDS: {', '.join(report['duplicateIds'])}")
        for d in report["dishes"]:
            non_info = [f for f in d["findings"] if f["severity"] != "info"]
            flag = "OK  " if d["structurallyValid"] else "FAIL"
            print(f"[{flag}] {d['id']:<24} status={d['verificationStatus']:<20} declared={d['declaredAllergens']} ing_matched={d['ingredientMatchedAllergens']}")
            for f in non_info:
                print(f"       - ({f['severity']}) {f['code']}: {f['detail']}")
        if report["pendingSourceVerificationCount"] > 0:
            print(
                f"NOTE: {report['pendingSourceVerificationCount']}/{report['total']} dish(es) are guardian_tested_only "
                "and still require restaurant recipe, serving-size, and nutrition source verification."
            )
    if report["blockingCount"] > 0:
        return 1
    if args.strict and report["warningCount"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
