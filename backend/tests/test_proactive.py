"""Proactive suggestions (plan Week 13, FR-REC-01): one closing suggestion from the top-ranked SAFE dish, added by the app."""
import copy

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import aria_router, deps
from app.aria import service
from app.llm.base import ModelTurn, ToolCall
from app.llm.fake import FakeChatProvider, FakeProvider
from app.memory import derive_fingerprint

from .conftest import DISHES, NOW, PROFILES, Dicts
from .test_aria import DishDicts

BODY = {"message": "Tell me something about lunch", "inputMode": "text", "language": "en"}
CATS = {"d1": "Pakistani Food", "d2": "Pakistani Food", "d3": "Desserts", "d4": "Fast Food", "d5": "Desserts"}
MENU = {k: {**copy.deepcopy(v), "category": CATS[k]} for k, v in DISHES.items()}


def client(provider, user="p1", fingerprint=None, menu=None):
    app = FastAPI()
    app.include_router(aria_router)
    app.dependency_overrides[deps.get_dish_store] = lambda: DishDicts(menu or MENU)
    app.dependency_overrides[deps.get_profile_store] = lambda: Dicts(PROFILES)
    app.dependency_overrides[deps.get_user_id] = lambda: user
    app.dependency_overrides[deps.get_intake_store] = lambda: deps.InMemoryIntakeStore()
    app.dependency_overrides[deps.get_now] = lambda: NOW
    app.dependency_overrides[deps.get_llm_provider] = lambda: provider
    app.dependency_overrides[deps.get_fingerprint_store] = lambda: (None if fingerprint is None else type("S", (), {"get": lambda self, u: fingerprint})())
    return TestClient(app)


def post(c, **kw):
    return c.post("/aria/message", json={**BODY, **kw}).json()


def test_single_call_reply_gets_one_closing_suggestion():
    out = post(client(FakeProvider("Lunch is a good time for something light.")))
    assert out["reply"] == "Lunch is a good time for something light. You might also like Seekh Kebab."


def test_agent_reply_gets_the_suggestion_too():
    p = FakeChatProvider([ModelTurn(tool_calls=[ToolCall("search_dishes", {"limit": 3})]), ModelTurn(text="Here is a light option.")])
    assert post(client(p))["reply"].endswith("You might also like Seekh Kebab.")


def test_no_suggestion_when_the_reply_already_names_the_dish():
    out = post(client(FakeProvider("The Seekh Kebab at 320 kcal is a light pick.")))
    assert out["reply"] == "The Seekh Kebab at 320 kcal is a light pick."


def test_no_suggestion_on_the_fallback():
    out = post(client(None))
    assert out["reply"] == service.T.REPLY["en"]["with_dishes"]  # the cards already carry the suggestion


def test_a_refusal_also_offers_a_safe_alternative():
    out = post(client(FakeProvider("x")), message="Is the Gulab Jamun OK for me?")  # dairy: blocked
    assert out["reply"] == "I can't recommend Gulab Jamun for you. Please ask restaurant staff. You might also like Seekh Kebab."


def test_urdu_sentence_and_name_fallback_to_english_when_there_is_no_urdu_name():
    assert post(client(FakeProvider("ٹھیک ہے۔")), language="ur")["reply"].endswith("آپ کو Seekh Kebab بھی پسند آ سکتی ہے۔")
    menu = copy.deepcopy(MENU); menu["d2"]["nameUr"] = "سیخ کباب"
    assert post(client(FakeProvider("ٹھیک ہے۔"), menu=menu), language="ur")["reply"].endswith("آپ کو سیخ کباب بھی پسند آ سکتی ہے۔")


@pytest.mark.parametrize("user", ["p1", "p2", "nogoal", "unknown"])
def test_the_suggested_dish_is_always_safe_for_that_customer(user):
    from app.api.allergy import guardian_result
    out = post(client(FakeProvider("Sure."), user))
    profile = PROFILES.get(user)
    eng = None if profile is None else {"allergens": profile.get("allergens")}
    for card in out["dishCards"]:
        assert guardian_result(MENU[card["dishId"]], eng, deps.get_rules(), NOW)["status"] == "SAFE"
    if not out["dishCards"]:
        assert "might also like" not in out["reply"]  # nothing safe to suggest: no suggestion


def test_the_suggestion_never_names_a_dish_that_is_not_safe():
    out = post(client(FakeProvider("Sure.")))
    for blocked in ("Biryani", "Gulab", "Burger", "Chaat"):
        assert blocked not in out["reply"]


def test_what_the_customer_asks_for_steers_the_suggestion():
    out = post(client(FakeProvider("Sure."), "p2"), message="I want something sweet")  # p2: Biryani and Gulab Jamun are safe
    assert out["dishCards"][0]["dishId"] == "d3" and out["reply"].endswith("You might also like Gulab Jamun.")


def test_a_request_that_cannot_be_matched_still_gets_a_suggestion():
    out = post(client(FakeProvider("Sure."), "p2"), message="something spicy")  # dishes carry no spice data
    assert out["dishCards"]


def test_taste_memory_changes_the_suggestion():
    menu = copy.deepcopy(MENU)
    menu["d1"]["calories"] = menu["d3"]["calories"] = 400  # equal fit, so taste decides
    get = {k: v for k, v in menu.items()}.get
    like_dessert = derive_fingerprint([{"type": "consumed", "dishId": "d3"}] * 3, get)
    like_curry = derive_fingerprint([{"type": "consumed", "dishId": "d1"}] * 3, get)
    assert post(client(FakeProvider("Sure."), "p2", like_dessert, menu))["dishCards"][0]["dishId"] == "d3"
    assert post(client(FakeProvider("Sure."), "p2", like_curry, menu))["dishCards"][0]["dishId"] == "d1"


def test_a_broken_memory_store_does_not_block_the_answer():
    class Broken:
        def get(self, u): raise RuntimeError("down")
    c = client(FakeProvider("Sure."))
    c.app.dependency_overrides[deps.get_fingerprint_store] = lambda: Broken()
    assert c.post("/aria/message", json=BODY).status_code == 200


def test_cards_respect_the_remaining_budget():
    from app.api.aria import _prepare
    class Intake:
        def consumed(self, u, d): return [{"confirmationId": "k", "dishId": "d2", "calories": 1700}]  # p1 goal 1800: 100 left
    out = _prepare("p1", DishDicts(MENU), Dicts(PROFILES), Intake(), deps.get_rules(), NOW, "en", None, "")
    assert out["cards"] == []  # the only safe dish (320 kcal) is over the remaining budget
