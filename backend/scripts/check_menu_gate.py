"""Read-only 20-dish menu release gate validator (S3-FM-19, FR-MENU-01 to 20, FR-ALG-11).

Validates one or more dish JSON seed files against SRS and Merged Plan release criteria.
Never writes to MongoDB and never changes lifecycle_state.

Run from the backend folder:
    python -m scripts.check_menu_gate --files seed/dishes.draft.json
    python -m scripts.check_menu_gate --files seed/dishes.draft.json --require-count 20 --require-live --assets-dir ..\\..\\zaad-assets\\models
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


def evaluate_menu_gate(
    files: list[str | Path],
    *,
    require_count: int = 20,
    require_live: bool = False,
    assets_dir: str | Path | None = None,
    max_glb_bytes: int = MAX_GLB_BYTES,
) -> dict[str, Any]:
    """Run all automated menu gate checks across one or more JSON seed files."""
    problems: list[str] = []
    dishes: list[Dish] = []
    seen_ids: set[str] = set()
    assets_path = Path(assets_dir) if assets_dir is not None else None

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

            if dish.category not in CATEGORIES:
                problems.append(f"{prefix}: invalid category {dish.category!r}")
            if require_live and dish.lifecycle_state != "live":
                problems.append(f"{prefix}: lifecycle_state is {dish.lifecycle_state!r}, not 'live'")

            for err in check_dish_safety(dish):
                problems.append(f"{prefix}: {err}")
            for err in _check_nutrition(dish):
                problems.append(f"{prefix}: {err}")
            for err in _check_bilingual(dish):
                problems.append(f"{prefix}: {err}")
            for err in _check_guardian_parity(dish):
                problems.append(f"{prefix}: {err}")
            for err in _check_assets(dish, assets_path, max_glb_bytes):
                problems.append(f"{prefix}: {err}")

    if len(dishes) < require_count:
        problems.append(f"dish count is {len(dishes)}, below required gate count {require_count}")

    categories = {cat: sum(1 for d in dishes if d.category == cat) for cat in sorted(CATEGORIES)}
    live_count = sum(1 for d in dishes if d.lifecycle_state == "live")
    return {
        "passed": not problems,
        "dish_count": len(dishes),
        "live_count": live_count,
        "required_count": require_count,
        "categories": categories,
        "problems": problems,
        "not_checked": list(NOT_CHECKED),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Run ZAAD 20-dish release gate checks (read-only)")
    parser.add_argument("--files", nargs="+", required=True, help="One or more dish JSON seed files")
    parser.add_argument("--require-count", type=int, default=20, help="Minimum number of dishes required (default 20)")
    parser.add_argument("--require-live", action="store_true", help="Require every dish to have lifecycle_state='live'")
    parser.add_argument("--assets-dir", default=None, help="Optional local models directory to check .glb/poster/thumb")
    args = parser.parse_args(argv)

    result = evaluate_menu_gate(
        args.files,
        require_count=args.require_count,
        require_live=args.require_live,
        assets_dir=args.assets_dir,
    )
    status = "GATE PASS" if result["passed"] else "GATE FAIL"
    print(
        f"{status}: dishes={result['dish_count']}/{result['required_count']} "
        f"live={result['live_count']} categories={result['categories']}"
    )
    for err in result["problems"]:
        print(f"  - {err}")
    print("Not checked (manual / external verification required):")
    for item in result["not_checked"]:
        print(f"  - {item}")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
