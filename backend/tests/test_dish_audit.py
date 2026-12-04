"""S3-KF-15: Tests for backend/scripts/audit_dishes.py against K1-K5, real seed/mock records, and clearly labelled synthetic fixtures."""
from __future__ import annotations

import copy
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import audit_dishes  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
K1_K5_PATH = Path(__file__).resolve().parents[1] / "data" / "dishes_k1_k5.json"
NOW = datetime(2026, 12, 3, 8, 0, tzinfo=timezone.utc)


def _codes(result: dict) -> set[str]:
    return {f["code"] for f in result["findings"]}


def _synthetic_base(**overrides) -> dict:
    """SYNTHETIC test fixture — not real restaurant data."""
    base = {
        "id": "synthetic-dish-01",
        "name": {"en": "Synthetic Rice Bowl", "ur": "مصنوعی چاول"},
        "description": {"en": "Synthetic test dish for audit verification.", "ur": "آڈٹ ٹیسٹ کے لیے مصنوعی ڈش۔"},
        "ingredients": ["rice", "salt", "cumin"],
        "allergen_ids": [],
        "trace_flags": [],
        "nutrition": {"calories_kcal": 250.0, "protein_g": 6.0, "carbs_g": 50.0, "fat_g": 3.0, "sugar_g": 1.0},
        "category": "Pakistani Food",
        "thumbnail_url": "",
        "poster_url": "",
        "glb_url": "",
        "updated_at": NOW.isoformat(),
    }
    base.update(overrides)
    return base


# ---- 1. Real K1-K5 draft records (S3-KF-16, read-only) ----
def test_audit_k1_to_k5_draft_records_are_structurally_valid_but_marked_guardian_tested_only():
    records = json.loads(K1_K5_PATH.read_text(encoding="utf-8"))
    report = audit_dishes.audit_dataset(records, now=NOW)
    assert report["total"] == 5
    assert report["structurallyValidCount"] == 5
    assert report["blockingCount"] == 0
    assert report["duplicateIds"] == []
    for d in report["dishes"]:
        assert d["structurallyValid"] is True
        assert d["verificationStatus"] == "guardian_tested_only"
        assert "source_verification_required" in _codes(d)
        assert "trace_flags_present" in _codes(d)
        assert d["declaredAllergens"] == d["ingredientMatchedAllergens"]


def test_audit_cli_exits_zero_on_k1_k5_and_does_not_modify_file(capsys):
    before = K1_K5_PATH.read_text(encoding="utf-8")
    code = audit_dishes.main([str(K1_K5_PATH)])
    after = K1_K5_PATH.read_text(encoding="utf-8")
    assert code == 0 and before == after
    out = capsys.readouterr().out
    assert "structurally_valid=5/5" in out


# ---- 2. Real test seed records from origin/s2-fm-09-dish-menu-seed (read-only via git show) ----
def test_audit_catches_real_seed_defects_from_s2_fm_09_branch():
    proc = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "show", "origin/s2-fm-09-dish-menu-seed:backend/seed/dishes.test.json"],
        capture_output=True, text=True,
    )
    if proc.returncode != 0:
        pytest.skip("origin/s2-fm-09-dish-menu-seed ref not available locally")
    seed_records = json.loads(proc.stdout)
    report = audit_dishes.audit_dataset(seed_records, now=NOW)
    by_id = {d["id"]: d for d in report["dishes"]}

    # All 3 test seed dishes lack Urdu names & descriptions
    for did in ("test-chicken-biryani", "test-chicken-burger", "test-gulab-jamun"):
        assert "missing_urdu_name" in _codes(by_id[did])
        assert "missing_urdu_description" in _codes(by_id[did])
        assert by_id[did]["structurallyValid"] is False

    # test-chicken-burger declares 'gluten' but 'bun' does not match gluten in safety-rules.json
    burger = by_id["test-chicken-burger"]
    assert burger["declaredAllergens"] == ["eggs", "gluten"]
    assert burger["ingredientMatchedAllergens"] == ["eggs"]
    assert "declared_not_in_ingredients" in _codes(burger)


# ---- 3. Real frontend mock records adapted read-only from integration/slice-3dec ----
def test_audit_catches_real_frontend_mock_defects_without_modifying_teammate_files():
    proc = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "show", "integration/slice-3dec:frontend/src/mocks/data.ts"],
        capture_output=True, text=True,
    )
    if proc.returncode != 0:
        pytest.skip("integration/slice-3dec ref not available locally")
    src = proc.stdout
    assert "dish-peanut-dessert" in src and "peanuts" in src and "category: 'Pakistani'" in src

    # Read-only adapter mirroring the exact fields present in frontend/src/mocks/data.ts
    adapted_mocks = [
        {"id": "dish-biryani", "name": {"en": "Chicken Biryani", "ur": "چکن بریانی"},
         "description": {"en": "Fragrant basmati rice with spiced chicken.", "ur": "خوشبودار باسمتی چاول اور مصالحے دار چکن۔"},
         "category": "Pakistani", "allergen_ids": []},
        {"id": "dish-peanut-dessert", "name": {"en": "Peanut Dessert", "ur": "مونگ پھلی کی مٹھائی"},
         "description": {"en": "A sweet dessert containing peanuts.", "ur": "مونگ پھلی سے بنی میٹھی مٹھائی۔"},
         "category": "Desserts", "allergen_ids": ["peanuts"]},
    ]
    report = audit_dishes.audit_dataset(adapted_mocks, now=NOW)
    by_id = {d["id"]: d for d in report["dishes"]}

    assert {"invalid_category", "missing_ingredients", "unverified_data"} <= _codes(by_id["dish-biryani"])
    assert {"invalid_allergen_id", "missing_ingredients", "unverified_data"} <= _codes(by_id["dish-peanut-dessert"])
    assert by_id["dish-peanut-dessert"]["verificationStatus"] == "needs_fixes"


# ---- 4. SYNTHETIC invalid records (explicitly synthetic test fixtures) ----
def test_synthetic_missing_urdu_is_flagged():
    rec = _synthetic_base(id="synthetic-missing-urdu", name={"en": "Plain Rice", "ur": ""}, description={"en": "Plain.", "ur": ""})
    res = audit_dishes.audit_dish(rec, now=NOW)
    assert {"missing_urdu_name", "missing_urdu_description"} <= _codes(res)
    assert res["structurallyValid"] is False


def test_synthetic_invalid_allergen_id_is_critical():
    rec = _synthetic_base(id="synthetic-bad-allergen", allergen_ids=["peanuts"])
    res = audit_dishes.audit_dish(rec, now=NOW)
    assert "invalid_allergen_id" in _codes(res)
    assert any(f["code"] == "invalid_allergen_id" and f["severity"] == "critical" for f in res["findings"])
    assert res["structurallyValid"] is False


def test_synthetic_ingredient_allergen_missing_from_declarations_is_high():
    rec = _synthetic_base(id="synthetic-undeclared-ing", ingredients=["rice", "ghee", "salt"], allergen_ids=[])
    res = audit_dishes.audit_dish(rec, now=NOW)
    assert res["ingredientMatchedAllergens"] == ["dairy"]
    assert res["declaredAllergens"] == []
    assert "ingredient_not_declared" in _codes(res)
    assert res["structurallyValid"] is False


def test_synthetic_declared_allergen_not_in_ingredients_is_reported_separately_as_medium():
    rec = _synthetic_base(id="synthetic-declared-only", ingredients=["rice", "salt"], allergen_ids=["soy"])
    res = audit_dishes.audit_dish(rec, now=NOW)
    assert "declared_not_in_ingredients" in _codes(res)
    assert "ingredient_not_declared" not in _codes(res)
    assert any(f["code"] == "declared_not_in_ingredients" and f["severity"] == "medium" for f in res["findings"])


def test_synthetic_missing_ingredients_and_stale_data_and_invalid_trace_flag():
    old_ts = (NOW - timedelta(days=45)).isoformat()
    rec = _synthetic_base(
        id="synthetic-stale-missing-trace",
        ingredients=[],
        trace_flags=["contains_unicorns"],
        updated_at=old_ts,
    )
    res = audit_dishes.audit_dish(rec, now=NOW)
    assert {"missing_ingredients", "stale_data", "invalid_trace_flag"} <= _codes(res)
    assert res["dataStatus"] == "stale"
    assert res["baselineVerdict"] == "UNAVAILABLE"
    assert res["structurallyValid"] is False


def test_synthetic_audit_never_mutates_input_record():
    rec = _synthetic_base(id="synthetic-immutable", ingredients=["rice", "ghee"], allergen_ids=[])
    snapshot = copy.deepcopy(rec)
    audit_dishes.audit_dish(rec, now=NOW)
    assert rec == snapshot


# ---- 5. CLI error handling, output formats, exit codes, and edge cases ----
def test_cli_malformed_json_returns_exit_2_without_traceback(tmp_path, capsys):
    bad_file = tmp_path / "malformed.json"
    bad_file.write_text('[{"id": "broken",', encoding="utf-8")
    code = audit_dishes.main([str(bad_file)])
    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert "malformed JSON" in captured.err
    assert "Traceback" not in captured.err


def test_cli_missing_file_returns_exit_2_without_traceback(tmp_path, capsys):
    missing_file = tmp_path / "does_not_exist.json"
    code = audit_dishes.main([str(missing_file)])
    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert "could not read" in captured.err
    assert "Traceback" not in captured.err


def test_cli_non_list_json_returns_exit_2(tmp_path, capsys):
    obj_file = tmp_path / "object.json"
    obj_file.write_text(json.dumps({"id": "not-a-list"}), encoding="utf-8")
    code = audit_dishes.main([str(obj_file)])
    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert "expected a JSON list" in captured.err


def test_cli_json_output_and_pending_source_verification_notice(capsys):
    code_json = audit_dishes.main(["--json", str(K1_K5_PATH)])
    json_out = capsys.readouterr()
    assert code_json == 0
    assert json_out.err == ""
    payload = json.loads(json_out.out)
    assert payload["total"] == 5
    assert payload["blockingCount"] == 0
    assert payload["warningCount"] == 0
    assert payload["pendingSourceVerificationCount"] == 5
    assert len(payload["dishes"]) == 5

    code_text = audit_dishes.main([str(K1_K5_PATH)])
    text_out = capsys.readouterr()
    assert code_text == 0
    assert "warnings=0" in text_out.out
    assert "NOTE: 5/5 dish(es) are guardian_tested_only" in text_out.out


def test_cli_blocking_findings_exit_1_and_strict_mode_on_warnings(tmp_path, capsys):
    fresh_ts = datetime.now(timezone.utc).isoformat()

    blocking_file = tmp_path / "blocking.json"
    blocking_rec = _synthetic_base(id="synthetic-cli-blocking", allergen_ids=["peanuts"], updated_at=fresh_ts)
    blocking_file.write_text(json.dumps([blocking_rec]), encoding="utf-8")
    code_blocking = audit_dishes.main([str(blocking_file)])
    out_blocking = capsys.readouterr().out
    assert code_blocking == 1
    assert "blocking=1" in out_blocking
    assert "invalid_allergen_id" in out_blocking

    warning_file = tmp_path / "warning.json"
    warning_rec = _synthetic_base(
        id="synthetic-cli-warning",
        ingredients=["rice", "salt"],
        allergen_ids=["soy"],
        updated_at=fresh_ts,
    )
    warning_file.write_text(json.dumps([warning_rec]), encoding="utf-8")

    code_default = audit_dishes.main([str(warning_file)])
    out_default = capsys.readouterr().out
    assert code_default == 0
    assert "blocking=0 | warnings=1" in out_default
    assert "declared_not_in_ingredients" in out_default

    code_strict = audit_dishes.main(["--strict", str(warning_file)])
    out_strict = capsys.readouterr().out
    assert code_strict == 1
    assert "warnings=1" in out_strict


def test_synthetic_non_dict_records_return_single_critical_invalid_record_type():
    for bad in (None, [1, 2], "bad-record", 42):
        res = audit_dishes.audit_dish(bad, now=NOW)
        assert res["id"] == "<invalid-record>"
        assert res["structurallyValid"] is False
        assert res["verificationStatus"] == "needs_fixes"
        assert res["dataStatus"] == "unverified"
        assert res["baselineVerdict"] == "UNAVAILABLE"
        assert len(res["findings"]) == 1
        assert res["findings"][0]["code"] == "invalid_record_type"
        assert res["findings"][0]["severity"] == "critical"

    report = audit_dishes.audit_dataset([None, "bad"], now=NOW)
    assert report["blockingCount"] == 2
    assert report["duplicateIds"] == []


def test_synthetic_duplicate_dish_ids_flagged_as_blocking():
    rec1 = _synthetic_base(id="synthetic-dup")
    rec2 = _synthetic_base(id="synthetic-dup")
    report = audit_dishes.audit_dataset([rec1, rec2], now=NOW)
    assert report["structurallyValidCount"] == 2
    assert report["duplicateIds"] == ["synthetic-dup"]
    assert report["blockingCount"] == 1


def test_synthetic_nutrition_sanity_warnings():
    rec_zero_kcal = _synthetic_base(
        id="synthetic-zero-kcal",
        nutrition={"calories_kcal": 0.0, "protein_g": 0.0, "carbs_g": 0.0, "fat_g": 0.0, "sugar_g": 0.0},
    )
    res_zero = audit_dishes.audit_dish(rec_zero_kcal, now=NOW)
    assert any(f["code"] == "non_positive_calories" and f["severity"] == "high" for f in res_zero["findings"])
    assert res_zero["structurallyValid"] is False

    rec_bad_macros = _synthetic_base(
        id="synthetic-bad-macros",
        nutrition={"calories_kcal": 400.0, "protein_g": 10.0, "carbs_g": 20.0, "fat_g": 5.0, "sugar_g": 25.0},
    )
    res_macros = audit_dishes.audit_dish(rec_bad_macros, now=NOW)
    assert any(f["code"] == "sugar_exceeds_carbs" and f["severity"] == "medium" for f in res_macros["findings"])
    assert any(f["code"] == "macro_calorie_mismatch" and f["severity"] == "medium" for f in res_macros["findings"])
    assert res_macros["structurallyValid"] is True


def test_synthetic_future_updated_at_is_unverified_and_unavailable():
    future_ts = (NOW + timedelta(days=5)).isoformat()
    rec = _synthetic_base(id="synthetic-future-ts", updated_at=future_ts)
    res = audit_dishes.audit_dish(rec, now=NOW)
    assert "unverified_data" in _codes(res)
    assert res["dataStatus"] == "unverified"
    assert res["baselineVerdict"] == "UNAVAILABLE"
    assert res["structurallyValid"] is False
