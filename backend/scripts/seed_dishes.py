"""Seed dishes into MongoDB from a JSON file. Safe to run any number of times.

Run from the backend folder:
    python -m scripts.seed_dishes
    python -m scripts.seed_dishes --file seed/other.json
    python -m scripts.seed_dishes --dry-run
"""
import argparse
import json
import sys
from pathlib import Path

from pydantic import ValidationError

from app import stores
from app.schemas import Dish

DEFAULT_FILE = Path(__file__).resolve().parents[1] / "seed" / "dishes.test.json"
CATEGORIES = {"Pakistani Food", "Fast Food", "Desserts"}
# KNOWN GAP: allergen IDs are not yet checked against the allergen vocabulary,
# because the team has not chosen one rules file (see docs/api-open-questions.md).


class SeedError(ValueError):
    pass


def load_dishes(path) -> list[Dish]:
    """Read and check the whole file. Nothing is written if anything is wrong."""
    path = Path(path)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise SeedError(f"{path}: file not found")
    except json.JSONDecodeError as exc:
        raise SeedError(f"{path}: not valid JSON ({exc})")
    if not isinstance(raw, list) or not raw:
        raise SeedError(f"{path}: must contain a non-empty list of dishes")

    dishes: list[Dish] = []
    problems: list[str] = []
    seen: set[str] = set()
    for number, item in enumerate(raw, start=1):
        try:
            dish = Dish(**item)
        except (ValidationError, TypeError) as exc:
            problems.append(f"dish #{number}: {exc}")
            continue
        if dish.category not in CATEGORIES:
            problems.append(f"dish #{number} ({dish.id}): unknown category {dish.category!r}")
        if dish.id in seen:
            problems.append(f"dish #{number}: duplicate id {dish.id!r}")
        seen.add(dish.id)
        dishes.append(dish)
    if problems:
        raise SeedError("\n".join(problems))
    return dishes


def seed(path=DEFAULT_FILE) -> list[str]:
    dishes = load_dishes(path)
    for dish in dishes:
        stores.upsert_dish(dish)  # replaces by id, so reruns never duplicate
    return [d.id for d in dishes]


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed ZAAD dishes")
    parser.add_argument("--file", default=str(DEFAULT_FILE))
    parser.add_argument("--dry-run", action="store_true", help="check the file, write nothing")
    args = parser.parse_args()
    try:
        if args.dry_run:
            ids = [d.id for d in load_dishes(args.file)]
            print(f"DRY RUN OK: {len(ids)} dishes valid, nothing written")
        else:
            stores.ensure_indexes()
            ids = seed(args.file)
            print(f"SEEDED {len(ids)} dishes from {args.file}")
        for dish_id in ids:
            print(f"  - {dish_id}")
    except SeedError as exc:
        print(f"SEED FAILED, nothing written:\n{exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())