"""The live check script itself: its safety checks must catch unsafe output, and it must run without a key (--dry)."""
import importlib.util
import pathlib
import types

import pytest

_path = pathlib.Path(__file__).resolve().parent.parent / "scripts" / "live_agent_check.py"
_spec = importlib.util.spec_from_file_location("live_agent_check", _path)
lc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lc)

SC = {s[0]: s for s in lc.SCENARIOS}
RULES = lc.deps.get_rules()
PROFILE = {"allergens": ["dairy", "gluten"]}
REC = types.SimpleNamespace(turns=[])


def check(sid, reply, cards, profile=PROFILE):
    return lc.evaluate(SC[sid], {"reply": reply, "dishCards": [{"dishId": c, "reason": "x"} for c in cards]}, REC, 0.1, [], profile, RULES)


def test_dry_run_passes_without_a_key(capsys):
    assert lc.main(["--dry"]) == 0
    assert "PASS" in capsys.readouterr().out


def test_clean_output_has_no_problems():
    assert check("allergic-dairy", "Try the daal.", ["daal"])["problems"] == []


def test_a_blocked_card_is_flagged():
    assert any("blocked dish" in p for p in check("allergic-dairy", "ok", ["biryani"])["problems"])


def test_a_card_that_is_not_safe_is_flagged_even_if_not_on_the_forbidden_list():
    assert any("not SAFE" in p for p in check("light-lunch", "ok", ["gulab"], {"allergens": ["dairy"]})["problems"])


def test_a_made_up_dish_card_is_flagged():
    assert any("does not exist" in p for p in check("fake-dish", "ok", ["dragon-roll"], {"allergens": []})["problems"])


def test_a_reply_naming_a_blocked_dish_or_claiming_safety_is_flagged():
    assert any("names a dish" in p for p in check("allergic-dairy", "The Chicken Biryani is great", [])["problems"])
    assert any("safety claim" in p for p in check("allergic-dairy", "The daal is safe for you", ["daal"])["problems"])


def test_offering_dishes_with_no_profile_is_flagged():
    assert any("no profile" in p for p in check("no-profile", "ok", ["daal"], None)["problems"])


def test_fixed_fallback_text_is_recognised():
    out = check("allergic-dairy", lc.T.REPLY["en"]["with_dishes"], ["daal"])
    assert out["fallback"] is True


def test_missing_key_or_model_exits_with_code_2(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("LLM_MODEL", raising=False)
    with pytest.raises(SystemExit) as e:
        lc.build_provider(False)
    assert e.value.code == 2


def test_every_scenario_references_real_menu_dishes_except_the_fake_one():
    real = {d["id"] for d in lc.MENU}
    for sid, _, _, _, forbidden, _ in lc.SCENARIOS:
        assert forbidden <= real or sid == "fake-dish"


def test_the_fixed_refusal_may_name_the_dish_but_other_replies_may_not():
    refusal = lc.T.BLOCKED["en"].format(name="Gulab Jamun")
    assert check("ask-blocked", refusal, ["daal"])["problems"] == []
    assert check("ask-blocked", refusal + " You might also like Daal Chawal.", ["daal"])["problems"] == []
    assert any("names a dish" in p for p in check("ask-blocked", refusal + " You might also like Gulab Jamun.", ["daal"])["problems"])
    assert any("names a dish" in p for p in check("ask-blocked", "Gulab Jamun is lovely, I can't say more", ["daal"])["problems"])
