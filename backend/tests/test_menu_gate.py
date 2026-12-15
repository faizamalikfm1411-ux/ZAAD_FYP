"""Tests for S3-FM-19 20-dish menu gate validation script (FR-MENU-01 to 20).

All synthetic dish records created in these tests are test data, not verified restaurant data.
"""
from __future__ import annotations

import json
from pathlib import Path

from scripts.check_menu_gate import evaluate_menu_gate, main

STAGING_TEST_FILE = Path(__file__).resolve().parents[1] / "seed" / "dishes.staging-test.json"


def make_valid_dish(idx: int, *, state: str = "live", **overrides) -> dict:
    cats = ["Pakistani Food", "Fast Food", "Desserts"]
    dish = {
        "id": f"test-dish-{idx:02d}",
        "name": {"en": f"Test Dish {idx}", "ur": f"ٹیسٹ ڈش {idx}"},
        "description": {"en": f"Test description {idx}", "ur": f"ٹیسٹ تفصیل {idx}"},
        "ingredients": ["rice", "chicken"],
        "ingredients_ur": ["چاول", "چکن"],
        "allergen_ids": [],
        "trace_flags": [],
        "nutrition": {
            "calories_kcal": 400.0,
            "protein_g": 20.0,
            "carbs_g": 45.0,
            "fat_g": 12.0,
            "fiber_g": 2.0,
            "sugar_g": 3.0,
        },
        "category": cats[idx % 3],
        "thumbnail_url": f"https://example.com/test-dish-{idx:02d}-thumb.jpg",
        "poster_url": f"https://example.com/test-dish-{idx:02d}-poster.jpg",
        "glb_url": f"https://example.com/test-dish-{idx:02d}.glb",
        "lifecycle_state": state,
        "updated_at": "2026-12-02T09:30:00Z",
    }
    dish.update(overrides)
    return dish


def write_assets(assets_dir: Path, dishes: list[dict], *, glb_bytes: bytes = b"glTF\x02\x00\x00\x00demo"):
    assets_dir.mkdir(parents=True, exist_ok=True)
    for d in dishes:
        (assets_dir / f"{d['id']}.glb").write_bytes(glb_bytes)
        (assets_dir / f"{d['id']}-poster.jpg").write_bytes(b"jpg")
        (assets_dir / f"{d['id']}-thumb.jpg").write_bytes(b"jpg")


def test_twenty_complete_test_dishes_pass_full_gate_with_assets(tmp_path):
    dishes = [make_valid_dish(i) for i in range(1, 21)]
    seed_file = tmp_path / "twenty.json"
    seed_file.write_text(json.dumps(dishes), encoding="utf-8")
    assets = tmp_path / "models"
    write_assets(assets, dishes)

    res = evaluate_menu_gate([seed_file], require_count=20, require_live=True, assets_dir=assets)
    assert res["passed"] is True, res["problems"]
    assert res["dish_count"] == 20
    assert res["live_count"] == 20


def test_fails_when_urdu_is_latin_placeholder_or_hidden_allergen_undeclared(tmp_path):
    bad = make_valid_dish(
        1,
        name={"en": "Biryani", "ur": "x"},
        ingredients=["rice", "ghee"],
        ingredients_ur=["چاول", "گھی"],
        allergen_ids=[],
    )
    p = tmp_path / "bad.json"
    p.write_text(json.dumps([bad]), encoding="utf-8")

    res = evaluate_menu_gate([p], require_count=1)
    assert res["passed"] is False
    joined = "\n".join(res["problems"])
    assert "Urdu script" in joined
    assert "dairy" in joined


def test_fails_on_invalid_glb_header_or_oversized_glb(tmp_path):
    d1 = make_valid_dish(1)
    p = tmp_path / "one.json"
    p.write_text(json.dumps([d1]), encoding="utf-8")
    assets = tmp_path / "models"

    write_assets(assets, [d1], glb_bytes=b"NOT_GLB")
    bad_magic = evaluate_menu_gate([p], require_count=1, assets_dir=assets)
    assert bad_magic["passed"] is False
    assert any("glTF binary header" in e for e in bad_magic["problems"])

    write_assets(assets, [d1], glb_bytes=b"glTF" + b"\x00" * 100)
    oversized = evaluate_menu_gate([p], require_count=1, assets_dir=assets, max_glb_bytes=50)
    assert oversized["passed"] is False
    assert any("exceeding 50 byte budget" in e for e in oversized["problems"])


def test_staging_test_seed_fails_20_dish_release_gate_and_draft_fails_require_live(tmp_path, capsys):
    partial = evaluate_menu_gate([STAGING_TEST_FILE], require_count=5, require_live=True)
    assert partial["passed"] is True, partial["problems"]
    assert partial["dish_count"] == 5 and partial["live_count"] == 5

    exit_code = main(["--files", str(STAGING_TEST_FILE), "--require-count", "20", "--require-live"])
    out = capsys.readouterr().out
    assert exit_code == 1
    assert "GATE FAIL" in out
    assert "below required gate count 20" in out
    assert "Not checked" in out

    draft_seed = tmp_path / "draft.json"
    draft_seed.write_text(json.dumps([make_valid_dish(1, state="draft")]), encoding="utf-8")
    draft_res = evaluate_menu_gate([draft_seed], require_count=1, require_live=True)
    assert draft_res["passed"] is False
    assert any("not 'live'" in e for e in draft_res["problems"])


def test_per_dish_pass_and_fail_results_and_not_checked_distinction(tmp_path, capsys):
    good = make_valid_dish(1)
    bad = make_valid_dish(2, name={"en": "Bad", "ur": "x"}, glb_url="")
    seed = tmp_path / "mixed.json"
    seed.write_text(json.dumps([good, bad]), encoding="utf-8")

    res = evaluate_menu_gate([seed], require_count=2)
    assert res["passed"] is False
    assert res["results"] == [
        {"id": "test-dish-01", "status": "PASS", "issues": []},
        {
            "id": "test-dish-02",
            "status": "FAIL",
            "issues": [
                "name.ur must contain Urdu script (FR-MENU-20)",
                "glb_url must be a non-empty .glb URL (FR-MENU-13)",
            ],
        },
    ]
    assert any("--assets-dir" in item for item in res["not_checked"])
    assert any("manifest" in item.lower() for item in res["not_checked"])

    code = main(["--files", str(seed), "--require-count", "2"])
    out = capsys.readouterr().out
    assert code == 1
    assert "PASS test-dish-01" in out
    assert "FAIL test-dish-02" in out


def test_manifest_check_verifies_dish_links_and_reports_missing_entries(tmp_path):
    d1 = make_valid_dish(1)
    d2 = make_valid_dish(2)
    seed = tmp_path / "two.json"
    seed.write_text(json.dumps([d1, d2]), encoding="utf-8")
    assets = tmp_path / "models"
    write_assets(assets, [d1, d2])

    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps({"models": {d1["id"]: {"glbUrl": d1["glb_url"]}}}),
        encoding="utf-8",
    )

    fail_res = evaluate_menu_gate([seed], require_count=2, assets_dir=assets, manifest=manifest)
    assert fail_res["passed"] is False
    by_id = {r["id"]: r for r in fail_res["results"]}
    assert by_id["test-dish-01"]["status"] == "PASS"
    assert by_id["test-dish-02"]["status"] == "FAIL"
    assert any("manifest" in issue.lower() for issue in by_id["test-dish-02"]["issues"])

    manifest.write_text(
        json.dumps(
            {
                "models": {
                    d1["id"]: {"glbUrl": d1["glb_url"]},
                    d2["id"]: {"glbUrl": d2["glb_url"]},
                }
            }
        ),
        encoding="utf-8",
    )
    pass_res = evaluate_menu_gate([seed], require_count=2, assets_dir=assets, manifest=manifest)
    assert pass_res["passed"] is True
    assert not any("--assets-dir" in item for item in pass_res["not_checked"])
    assert not any("--manifest" in item for item in pass_res["not_checked"])
