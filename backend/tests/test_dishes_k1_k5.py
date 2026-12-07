"""S3-KF-16: Automated schema, allergen, Guardian, doc-sync, and MongoDB/ARIA checks for dishes K1 to K5.

Note: Schema and Atwater macro arithmetic checks do NOT prove nutritional accuracy against a restaurant or USDA source;
see docs/dishes-k1-k5.md for pending nutrition/serving-size verification requirements.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import mongomock
from fastapi.testclient import TestClient

from app import stores
from app.api import deps
from app.api.allergy import guardian_result
from app.guardian import evaluate_dish, load_default_rules
from app.llm.base import ModelTurn, ToolCall
from app.llm.fake import FakeChatProvider
from app.main import app
from app.schemas import Dish, LocalizedText, Nutrition, Profile

DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "dishes_k1_k5.json"
DOC_PATH = Path(__file__).resolve().parents[2] / "docs" / "dishes-k1-k5.md"
RULES = load_default_rules()
ALL_ALLERGEN_IDS = [a["id"] for a in RULES["allergens"]]
NOW = datetime(2026, 12, 3, 8, 0, tzinfo=timezone.utc)
VALID_CATEGORIES = {"Pakistani Food", "Fast Food", "Desserts"}
EXPECTED_IDS = ["k4-prawn-masala", "k5-chocolate-brownie", "k1-ras-malai", "k2-chicken-tikka", "k3-fish-fry"]


def _load_raw() -> list[dict]:
    return json.loads(DATA_PATH.read_text(encoding="utf-8"))


def _load_models() -> list[Dish]:
    return [Dish.model_validate(item) for item in _load_raw()]


def test_k1_to_k5_parse_into_production_dish_schema_and_have_clean_metadata():
    dishes = _load_models()
    assert [d.id for d in dishes] == EXPECTED_IDS
    by_id = {d.id: d for d in dishes}

    for d in dishes:
        assert d.name.en.strip() and d.name.ur.strip()
        assert any("\u0600" <= ch <= "\u06ff" for ch in d.name.ur)
        assert d.description.en.strip() and d.description.ur.strip()
        assert any("\u0600" <= ch <= "\u06ff" for ch in d.description.ur)
        assert d.category in VALID_CATEGORIES
        norm_ings = [i.strip().lower() for i in d.ingredients]
        assert len(norm_ings) >= 5 and len(norm_ings) == len(set(norm_ings)), f"duplicate ingredient in {d.id}"
        # Internal macro arithmetic sanity only (not proof of nutritional accuracy)
        n = d.nutrition
        assert n.calories_kcal > 0 and n.sugar_g <= n.carbs_g
        atwater = 4 * n.protein_g + 4 * n.carbs_g + 9 * n.fat_g
        assert abs(n.calories_kcal - atwater) <= 15.0, f"{d.id} macro arithmetic drift: {n.calories_kcal} vs {atwater}"

    # K3 specific fixes: no duplicate bare "fish" alongside "rohu fish", and Urdu description mentions mustard oil
    k3 = by_id["k3-fish-fry"]
    assert "rohu fish" in k3.ingredients and "fish" not in k3.ingredients
    assert "سرسوں" in k3.description.ur


def test_k1_to_k5_allergen_ids_and_trace_flags_are_canonical():
    valid_allergens = set(ALL_ALLERGEN_IDS)
    valid_traces = set(RULES["traceFlags"])
    for d in _load_models():
        assert d.allergen_ids, f"{d.id} should declare expected allergens"
        assert len(d.allergen_ids) == len(set(d.allergen_ids))
        assert set(d.allergen_ids) <= valid_allergens
        assert set(d.trace_flags) <= valid_traces


def test_k1_to_k5_ingredients_and_allergen_ids_match_bidirectionally_under_guardian():
    """Exact bidirectional check across all 10 allergens:
    1) Every declared allergen triggers DANGER via both full Guardian and ingredient-only scanning.
    2) No undeclared allergen is triggered by any ingredient (ing_matched == declared).
    3) Zero-allergen profile -> SAFE; unrelated allergen with trace_flags -> CAUTION."""
    for d in _load_models():
        engine_dish = deps.dish_to_engine(d)

        # 1. Zero-allergen user -> SAFE
        safe_res = guardian_result(engine_dish, {"allergens": []}, RULES, NOW)
        assert safe_res["status"] == "SAFE" and safe_res["blocked"] is False

        # 2. Exact bidirectional match across ALL 10 canonical allergens (catches both missing & undeclared allergens)
        ing_only = {"ingredients": d.ingredients, "allergens": [], "traces": [], "dataStatus": "verified"}
        all_res = evaluate_dish(ing_only, {"allergens": ALL_ALLERGEN_IDS}, RULES)
        ing_matched = sorted({m["allergenId"] for m in all_res["matches"]})
        assert ing_matched == sorted(d.allergen_ids), f"{d.id}: ing_matched={ing_matched} != declared={sorted(d.allergen_ids)}"

        for aid in d.allergen_ids:
            full_res = guardian_result(engine_dish, {"allergens": [aid]}, RULES, NOW)
            assert full_res["status"] == "DANGER" and full_res["blocked"] is True

        # 3. Unrelated allergen triggers CAUTION when trace_flags are present
        unrelated = "sesame"
        assert unrelated not in d.allergen_ids
        caution_res = guardian_result(engine_dish, {"allergens": [unrelated]}, RULES, NOW)
        assert caution_res["status"] == "CAUTION" and caution_res["requiresStaffConfirmation"] is True


def test_handoff_doc_lists_all_ids_full_ingredients_and_unverified_nutrition_disclaimer():
    doc = DOC_PATH.read_text(encoding="utf-8")
    assert "UNVERIFIED DRAFT ESTIMATES" in doc
    assert "Pending confirmation" in doc
    assert "S3-KF-14" in doc and "prawn" in doc
    for d in _load_models():
        assert d.id in doc and d.name.en in doc and d.name.ur in doc
        for ing in d.ingredients:
            assert f"`{ing}`" in doc, f"ingredient {ing!r} for {d.id} missing from docs/dishes-k1-k5.md"


def test_k1_to_k5_work_end_to_end_through_mongo_stores_allergy_and_aria(monkeypatch):
    db = mongomock.MongoClient().zaad
    monkeypatch.setattr(stores, "get_db", lambda: db)
    dishes = _load_models()
    by_id = {d.id: d for d in dishes}
    for d in dishes:
        stores.upsert_dish(d)
    # Add one trace-free SAFE baseline dish so refusal alternative cards are non-vacuously verified
    baseline = Dish(
        id="baseline-daal",
        name=LocalizedText(en="Daal Chawal", ur="دال چاول"),
        description=LocalizedText(en="Plain lentil curry and steamed rice.", ur="سادہ دال چاول۔"),
        ingredients=["lentils", "rice", "cumin", "salt"],
        allergen_ids=[],
        trace_flags=[],
        nutrition=Nutrition(calories_kcal=380.0, protein_g=14.0, carbs_g=62.0, fat_g=8.0, sugar_g=2.0),
        category="Pakistani Food",
        thumbnail_url="",
        poster_url="",
        glb_url="",
        updated_at=NOW,
    )
    stores.upsert_dish(baseline)
    stores.save_profile(Profile(
        user_id="kf_shellfish", allergen_ids=["shellfish"], calorie_goal=2000,
        diet_type="maintenance", language="en", profile_complete=True, updated_at=NOW,
    ))
    stores.save_profile(Profile(
        user_id="kf_clean", allergen_ids=[], calorie_goal=2000,
        diet_type="maintenance", language="ur", profile_complete=True, updated_at=NOW,
    ))

    p = FakeChatProvider([
        ModelTurn(tool_calls=[ToolCall("recommend", {"limit": 3})]),
        lambda msgs: ModelTurn(text=f"آپ کے لیے {msgs[-1]['result']['dishes'][0]['name']} ایک اچھا انتخاب ہے۔"),
    ])
    current = {"uid": "kf_shellfish"}
    app.dependency_overrides.update({
        deps.get_user_id: lambda: current["uid"],
        deps.get_llm_provider: lambda: p,
        deps.get_fingerprint_store: lambda: None,
        deps.get_now: lambda: NOW,
    })
    try:
        client = TestClient(app)
        # 1. Shellfish-allergic user: K4 is DANGER, other K1-K5 are CAUTION (trace_flags), baseline-daal is SAFE
        v_k4 = client.post("/allergy/check", json={"dishId": "k4-prawn-masala"}).json()
        assert v_k4["status"] == "DANGER" and v_k4["blocked"] is True
        for other_id in ("k5-chocolate-brownie", "k1-ras-malai", "k2-chicken-tikka", "k3-fish-fry"):
            assert client.post("/allergy/check", json={"dishId": other_id}).json()["status"] == "CAUTION"

        r_refuse = client.post("/aria/message", json={"message": "Can I eat Prawn Masala?", "inputMode": "text", "language": "en"})
        assert r_refuse.status_code == 200
        refuse_body = r_refuse.json()
        assert refuse_body["reply"].startswith("I can't recommend Prawn Masala for you.")
        # Non-vacuous card check: exactly the SAFE baseline is offered; DANGER K4 and CAUTION K1-K3/K5 are excluded
        assert [c["dishId"] for c in refuse_body["dishCards"]] == ["baseline-daal"]
        assert p.calls == []  # deterministic refusal without LLM call

        # 2. Clean profile in Urdu: K1-K5 + baseline are SAFE, 3 cards returned, exact localized Urdu dish name in reply
        current["uid"] = "kf_clean"
        r_ur = client.post("/aria/message", json={"message": "میرے لیے کھانا تجویز کریں", "inputMode": "text", "language": "ur"})
        assert r_ur.status_code == 200
        ur_body = r_ur.json()
        assert len(ur_body["dishCards"]) == 3
        for card in ur_body["dishCards"]:
            assert client.post("/allergy/check", json={"dishId": card["dishId"]}).json()["status"] == "SAFE"
        top_id = ur_body["dishCards"][0]["dishId"]
        expected_ur_name = baseline.name.ur if top_id == "baseline-daal" else by_id[top_id].name.ur
        assert expected_ur_name in ur_body["reply"]
    finally:
        app.dependency_overrides.clear()
