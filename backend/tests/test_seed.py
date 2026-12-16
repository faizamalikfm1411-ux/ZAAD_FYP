import json
from pathlib import Path

import pytest

from app import stores
from app.rule_ids import trace_flags
from scripts.seed_dishes import DEFAULT_FILE, SeedError, load_dishes, seed

SEED_DIR = Path(__file__).resolve().parents[1] / "seed"


def dish_dict(dish_id="seed-1", category="Pakistani Food"):
    return {
        "id": dish_id,
        "name": {"en": "Name", "ur": ""},
        "description": {"en": "Text", "ur": ""},
        "ingredients": ["rice"],
        "allergen_ids": [],
        "trace_flags": [],
        "nutrition": {
            "calories_kcal": 400,
            "protein_g": 10,
            "carbs_g": 50,
            "fat_g": 10,
            "fiber_g": 2,
            "sugar_g": 2,
        },
        "category": category,
        "thumbnail_url": "https://example.com/t.jpg",
        "poster_url": "https://example.com/p.jpg",
        "glb_url": "https://example.com/m.glb",
        "lifecycle_state": "draft",
        "updated_at": "2026-11-24T09:00:00Z",
    }


def write(tmp_path, data):
    path = tmp_path / "dishes.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_the_committed_test_seed_file_is_valid_and_marked_as_test_data(db):
    dishes = load_dishes(DEFAULT_FILE)
    assert len(dishes) >= 2
    assert all(d.id.startswith("test-") for d in dishes)


def test_seed_glob_selects_only_dish_json_files(tmp_path):
    committed = {p.name for p in SEED_DIR.glob("dishes*.json")}
    assert {"dishes.test.json", "dishes.staging-test.json"} <= committed
    assert "demo_profile.test.json" not in committed

    for name in ("dishes.demo.json", "dishes.staging-test.json", "demo_profile.test.json", "other.json"):
        (tmp_path / name).write_text("[]", encoding="utf-8")
    selected = sorted(p.name for p in tmp_path.glob("dishes*.json"))
    assert selected == ["dishes.demo.json", "dishes.staging-test.json"]


def test_all_seed_files_use_only_known_trace_flags_from_rules():
    known_flags = trace_flags()
    seed_files = sorted(SEED_DIR.glob("dishes*.json"))
    assert seed_files, "expected at least one seed JSON file"
    for path in seed_files:
        raw = json.loads(path.read_text(encoding="utf-8"))
        assert isinstance(raw, list) and raw, f"{path.name} must be a non-empty dish list"
        for dish in raw:
            for flag in dish.get("trace_flags", []):
                assert flag in known_flags, (
                    f"{path.name} dish {dish.get('id')!r} uses unknown trace_flag {flag!r}; "
                    f"allowed: {sorted(known_flags)}"
                )


def test_seed_writes_the_dishes(db, tmp_path):
    ids = seed(write(tmp_path, [dish_dict("a"), dish_dict("b")]))
    assert ids == ["a", "b"]
    assert len(stores.list_dishes()) == 2


def test_running_the_seed_twice_makes_no_duplicates(db, tmp_path):
    path = write(tmp_path, [dish_dict("a"), dish_dict("b")])
    seed(path)
    seed(path)
    assert len(stores.list_dishes()) == 2


def test_changing_the_file_updates_a_dish_instead_of_duplicating_it(db, tmp_path):
    seed(write(tmp_path, [dish_dict("a")]))
    changed = dish_dict("a")
    changed["name"]["en"] = "New name"
    seed(write(tmp_path, [changed]))
    assert len(stores.list_dishes()) == 1
    assert stores.get_dish("a").name.en == "New name"


def test_one_bad_dish_means_nothing_is_written(db, tmp_path):
    bad = dish_dict("bad")
    del bad["nutrition"]
    with pytest.raises(SeedError):
        seed(write(tmp_path, [dish_dict("good"), bad]))
    assert stores.list_dishes() == []


def test_fiber_is_required(db, tmp_path):
    bad = dish_dict("a")
    del bad["nutrition"]["fiber_g"]
    with pytest.raises(SeedError):
        seed(write(tmp_path, [bad]))
    assert stores.list_dishes() == []


def test_urdu_ingredients_must_match_the_english_list(db, tmp_path):
    bad = dish_dict("a")
    bad["ingredients_ur"] = ["one", "two"]  # English list has one item
    with pytest.raises(SeedError):
        seed(write(tmp_path, [bad]))
    assert stores.list_dishes() == []


def test_unknown_category_is_rejected(db, tmp_path):
    with pytest.raises(SeedError, match="unknown category"):
        seed(write(tmp_path, [dish_dict("a", category="Biryani")]))
    assert stores.list_dishes() == []


def test_duplicate_ids_in_the_file_are_rejected(db, tmp_path):
    with pytest.raises(SeedError, match="duplicate id"):
        seed(write(tmp_path, [dish_dict("a"), dish_dict("a")]))
    assert stores.list_dishes() == []


def test_unknown_allergen_id_is_rejected(db, tmp_path):
    bad = dish_dict("a")
    bad["allergen_ids"] = ["halal"]
    with pytest.raises(SeedError, match="unknown allergen id"):
        seed(write(tmp_path, [bad]))
    assert stores.list_dishes() == []


def test_unknown_trace_flag_is_rejected(db, tmp_path):
    bad = dish_dict("a")
    bad["trace_flags"] = ["mystery_flag"]
    with pytest.raises(SeedError, match="unknown trace flag"):
        seed(write(tmp_path, [bad]))
    assert stores.list_dishes() == []


def test_allergen_hidden_in_ingredients_must_be_declared(db, tmp_path):
    bad = dish_dict("a")
    bad["ingredients"] = ["whey"]
    bad["allergen_ids"] = []
    with pytest.raises(SeedError, match="does not declare"):
        seed(write(tmp_path, [bad]))
    assert stores.list_dishes() == []


def test_live_dish_without_urdu_is_rejected(db, tmp_path):
    bad = dish_dict("a")
    bad["lifecycle_state"] = "live"
    with pytest.raises(SeedError, match="Urdu"):
        seed(write(tmp_path, [bad]))
    assert stores.list_dishes() == []


def test_live_dish_with_full_urdu_is_accepted(db, tmp_path):
    ok = dish_dict("a")
    ok["lifecycle_state"] = "live"
    ok["name"]["ur"] = "x"
    ok["description"]["ur"] = "x"
    ok["ingredients_ur"] = ["x"]
    assert seed(write(tmp_path, [ok])) == ["a"]
