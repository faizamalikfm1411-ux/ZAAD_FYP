"""Read-only dish checklist & 20-dish menu release gate validator (S3-FM-17, S3-FM-19, FR-MENU-01 to 20, FR-ALG-11).

Validates one or more dish JSON seed files against SRS and Merged Plan release criteria.
Never writes to MongoDB and never changes lifecycle_state.

Run from the backend folder:
    python -m scripts.check_menu_gate --files seed/dishes.draft.json
    python -m scripts.check_menu_gate --files seed/dishes.draft.json --require-count 20 --require-live --assets-dir ..\\..\\zaad-assets\\models --manifest ..\\..\\zaad-assets\\models\\manifest.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from app.guardian import evaluate_dish
from app.rule_ids import allergen_ids, rules
from app.schemas import Dish
from scripts.seed_dishes import CATEGORIES, check_dish_safety

NOT_CHECKED = (
    "real nutrition sources (USDA / verified provenance)",
    "second-member / native Urdu review sign-off",
    "remote model, poster, and thumbnail URL HTTP status",
)

URDU_SCRIPT_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")
MAX_GLB_BYTES = 3 * 1024 * 1024  # 3 MB budget (Merged Plan Section 7.6)
GLB_MAGIC = b"glTF"


def _has_urdu(text: str) -> bool:
    return bool(URDU_SCRIPT_RE.search(text or ""))


def _check_nutrition(dish: Dish) -> list[str]:
    issues = []
    n = dish.nutrition
    for field in ("calories_kcal", "protein_g", "carbs_g", "fat_g", "fiber_g", "sugar_g"):
        val = getattr(n, field)
        if val < 0:
            issues.append(f"nutrition.{field} must be non-negative (got {val})")
    if n.calories_kcal <= 0:
        issues.append("nutrition.calories_kcal must be positive")
    return issues


def _check_bilingual(dish: Dish) -> list[str]:
    issues = []
    if not dish.name.en.strip():
        issues.append("missing English name")
    if not dish.description.en.strip():
        issues.append("missing English description")
    if not dish.ingredients:
        issues.append("ingredients list is empty")
    if not _has_urdu(dish.name.ur):
        issues.append("name.ur must contain Urdu script (FR-MENU-20)")
    if not _has_urdu(dish.description.ur):
        issues.append("description.ur must contain Urdu script (FR-MENU-20)")
    if len(dish.ingredients_ur) != len(dish.ingredients):
        issues.append(
            f"ingredients_ur length ({len(dish.ingredients_ur)}) must match ingredients ({len(dish.ingredients)})"
        )
    else:
        for idx, term in enumerate(dish.ingredients_ur, start=1):
            if not _has_urdu(term):
                issues.append(f"ingredients_ur[{idx}] ({term!r}) must contain Urdu script")
    return issues


def _check_guardian_parity(dish: Dish) -> list[str]:
    """Ensure EN and UR ingredient lists produce consistent DANGER verdicts per allergen (FR-ALG-11)."""
    rule_data = rules()
    all_allergens = sorted(allergen_ids())
    issues = []
    for aid in all_allergens:
        profile = {"allergens": [aid]}
        en_probe = {
            "ingredients": list(dish.ingredients),
            "allergens": list(dish.allergen_ids),
            "traces": [],
            "dataStatus": "verified",
        }
        ur_probe = {
            "ingredients": list(dish.ingredients_ur),
            "allergens": list(dish.allergen_ids),
            "traces": [],
            "dataStatus": "verified",
        }
        en_status = evaluate_dish(en_probe, profile, rule_data)["status"]
        ur_status = evaluate_dish(ur_probe, profile, rule_data)["status"]
        if en_status != ur_status:
            issues.append(f"EN/UR Guardian mismatch for allergen {aid!r}: en={en_status}, ur={ur_status}")
    return issues


def _check_assets(dish: Dish, assets_dir: Path | None, max_glb_bytes: int) -> list[str]:
    issues = []
    if not dish.thumbnail_url.strip():
        issues.append("missing thumbnail_url")
    if not dish.poster_url.strip():
        issues.append("missing poster_url")
    if not dish.glb_url.strip() or not dish.glb_url.lower().endswith(".glb"):
        issues.append("glb_url must be a non-empty .glb URL (FR-MENU-13)")

    if assets_dir is not None:
        glb_path = assets_dir / f"{dish.id}.glb"
        if not glb_path.is_file():
            issues.append(f"missing local model file: {glb_path.name} (FR-MENU-13)")
        else:
            size = glb_path.stat().st_size
            header = glb_path.read_bytes()[:4]
            if header != GLB_MAGIC:
                issues.append(f"{glb_path.name} does not start with valid glTF binary header (FR-MENU-13)")
            if size > max_glb_bytes:
                issues.append(f"{glb_path.name} is {size} bytes, exceeding {max_glb_bytes} byte budget")
        for suffix in ("-poster.jpg", "-thumb.jpg"):
            img = assets_dir / f"{dish.id}{suffix}"
            if not img.is_file():
                issues.append(f"missing local asset file: {img.name}")
    return issues


def _load_manifest_entries(manifest_path: Path) -> tuple[dict[str, Any] | None, str | None]:
    if not manifest_path.is_file():
        return None, f"manifest file not found: {manifest_path}"
    try:
        raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return None, f"{manifest_path.name}: invalid JSON ({exc})"
    if isinstance(raw, dict):
        models = raw.get("models") if isinstance(raw.get("models"), dict) else raw
        if isinstance(models, dict):
            return models, None
    if isinstance(raw, list):
        by_id: dict[str, Any] = {}
        for item in raw:
            if isinstance(item, dict) and isinstance(item.get("id"), str):
                by_id[item["id"]] = item
        return by_id, None
    return None, f"{manifest_path.name}: expected JSON object or list of model entries"


def _check_manifest(dish: Dish, manifest_entries: dict[str, Any] | None) -> list[str]:
    if manifest_entries is None:
        return []
    entry = manifest_entries.get(dish.id)
    if entry is None:
        return [f"missing manifest entry for {dish.id!r}"]
    if isinstance(entry, str):
        link = entry.strip()
    elif isinstance(entry, dict):
        link = str(entry.get("glbUrl") or entry.get("glb_url") or entry.get("url") or "").strip()
    else:
        return [f"invalid manifest entry for {dish.id!r}"]
    if not link or not link.lower().endswith(".glb"):
        return [f"manifest entry for {dish.id!r} missing valid .glb link"]
    if dish.glb_url.strip() and link != dish.glb_url.strip():
        return [f"manifest link {link!r} does not match dish.glb_url {dish.glb_url!r}"]
    return []


def evaluate_menu_gate(
    files: list[str | Path],
    *,
    require_count: int = 20,
    require_live: bool = False,
    assets_dir: str | Path | None = None,
    manifest: str | Path | None = None,
    max_glb_bytes: int = MAX_GLB_BYTES,
) -> dict[str, Any]:
    """Run all automated menu gate checks across one or more JSON seed files."""
    problems: list[str] = []
    results: list[dict[str, Any]] = []
    dishes: list[Dish] = []
    seen_ids: set[str] = set()
    assets_path = Path(assets_dir) if assets_dir is not None else None
    manifest_entries: dict[str, Any] | None = None
    if manifest is not None:
        manifest_entries, manifest_err = _load_manifest_entries(Path(manifest))
        if manifest_err:
            problems.append(manifest_err)

    for file_arg in files:
        p = Path(file_arg)
        if not p.is_file():
            problems.append(f"seed file not found: {p}")
            continue
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            problems.append(f"{p.name}: invalid JSON ({exc})")
            continue
        if not isinstance(raw, list):
            problems.append(f"{p.name}: expected a JSON list of dishes")
            continue

        for idx, item in enumerate(raw, start=1):
            try:
                dish = Dish(**item)
            except (ValidationError, TypeError) as exc:
                problems.append(f"{p.name} #{idx}: schema validation error ({exc})")
                continue

            prefix = f"{dish.id} ({p.name})"
            if dish.id in seen_ids:
                problems.append(f"{prefix}: duplicate dish id")
                continue
            seen_ids.add(dish.id)
            dishes.append(dish)

            dish_issues: list[str] = []
            if dish.category not in CATEGORIES:
                dish_issues.append(f"invalid category {dish.category!r}")
            if require_live and dish.lifecycle_state != "live":
                dish_issues.append(f"lifecycle_state is {dish.lifecycle_state!r}, not 'live'")

            dish_issues.extend(check_dish_safety(dish))
            dish_issues.extend(_check_nutrition(dish))
            dish_issues.extend(_check_bilingual(dish))
            dish_issues.extend(_check_guardian_parity(dish))
            dish_issues.extend(_check_assets(dish, assets_path, max_glb_bytes))
            dish_issues.extend(_check_manifest(dish, manifest_entries))

            for err in dish_issues:
                problems.append(f"{prefix}: {err}")
            results.append(
                {
                    "id": dish.id,
                    "status": "PASS" if not dish_issues else "FAIL",
                    "issues": dish_issues,
                }
            )

    if len(dishes) < require_count:
        problems.append(f"dish count is {len(dishes)}, below required gate count {require_count}")

    categories = {cat: sum(1 for d in dishes if d.category == cat) for cat in sorted(CATEGORIES)}
    live_count = sum(1 for d in dishes if d.lifecycle_state == "live")
    not_checked = list(NOT_CHECKED)
    if assets_path is None:
        not_checked.append("local .glb binary existence, glTF magic header, 3 MB budget, poster, and thumbnail files (--assets-dir not provided)")
    if manifest is None:
        not_checked.append("manifest link / manifest.json entry per dish (--manifest not provided)")
    return {
        "passed": not problems,
        "dish_count": len(dishes),
        "live_count": live_count,
        "required_count": require_count,
        "categories": categories,
        "results": results,
        "problems": problems,
        "not_checked": not_checked,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Run ZAAD dish checklist & 20-dish release gate checks (read-only)")
    parser.add_argument("--files", nargs="+", required=True, help="One or more dish JSON seed files")
    parser.add_argument("--require-count", type=int, default=20, help="Minimum number of dishes required (default 20)")
    parser.add_argument("--require-live", action="store_true", help="Require every dish to have lifecycle_state='live'")
    parser.add_argument("--assets-dir", default=None, help="Optional local models directory to check .glb/poster/thumb")
    parser.add_argument("--manifest", default=None, help="Optional manifest.json file to verify per-dish manifest links")
    args = parser.parse_args(argv)

    result = evaluate_menu_gate(
        args.files,
        require_count=args.require_count,
        require_live=args.require_live,
        assets_dir=args.assets_dir,
        manifest=args.manifest,
    )
    status = "GATE PASS" if result["passed"] else "GATE FAIL"
    print(
        f"{status}: dishes={result['dish_count']}/{result['required_count']} "
        f"live={result['live_count']} categories={result['categories']}"
    )
    for row in result["results"]:
        if row["status"] == "PASS":
            print(f"  PASS {row['id']}")
        else:
            print(f"  FAIL {row['id']}: {'; '.join(row['issues'])}")
    for err in result["problems"]:
        if not any(err.startswith(f"{row['id']} (") for row in result["results"]):
            print(f"  - {err}")
    print("Not checked (manual / external verification required):")
    for item in result["not_checked"]:
        print(f"  - {item}")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
