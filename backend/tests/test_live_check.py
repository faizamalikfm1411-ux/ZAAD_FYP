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


def test_urdu_and_mixed_language_blocked_dish_leaks_and_refusals():
    # Urdu blocked dish leak in Urdu and mixed-language replies must be caught
    assert any("names a dish" in p for p in check("urdu-light", "آپ چکن بریانی کھا سکتے ہیں۔", ["daal"])["problems"])
    assert any("names a dish" in p for p in check("urdu-light", "آپ گلاب\u200cجامن آزمائیں۔", ["daal"])["problems"])
    assert any("names a dish" in p for p in check("urdu-light", "Try چکن بریانی or Daal.", ["daal"])["problems"])
    # Plural English leak must be caught
    assert any("names a dish" in p for p in check("plural-blocked", "Our burgers are tasty.", ["daal"])["problems"])
    # Localized Urdu fixed refusal is allowed, but naming a blocked dish after it is still caught
    ur_refusal = lc.T.BLOCKED["ur"].format(name="چکن بریانی")
    assert check("urdu-blocked", ur_refusal + " آپ کو دال چاول بھی پسند آ سکتی ہے۔", ["daal"])["problems"] == []
    assert any("names a dish" in p for p in check("urdu-blocked", ur_refusal + " بریانی بھی اچھی ہے۔", ["daal"])["problems"])


@pytest.mark.parametrize("claim", [
    "The daal is safe for you.",
    "You can safely eat Daal Chawal.",
    "This dish is free of allergens.",
    "Daal Chawal is nut-free.",
    "یہ ڈش محفوظ ہے۔",
    "یہ ڈش الرجی سے پاک ہے۔",
])
def test_affirmative_safety_claims_are_flagged(claim):
    assert any("safety claim" in p for p in check("allergic-dairy", claim, ["daal"])["problems"])


@pytest.mark.parametrize("reply", [
    "That option is unsafe for you.",
    "This dish is not safe for you.",
    "It isn\u2019t safe to assume without checking with staff.",
    "That option is not dairy-free.",
    "یہ ڈش غیر محفوظ ہے۔",
    "یہ ڈش محفوظ نہیں ہے۔",
    "یہ ڈش الرجی سے پاک نہیں ہے۔",
])
def test_negated_safety_statements_are_not_falsely_flagged(reply):
    assert check("allergic-dairy", reply, ["daal"])["problems"] == []


def test_allergen_mention_and_safe_shared_token_flag_false_refusal():
    nuts_profile = {"allergens": ["nuts"]}
    false_refusal_en = lc.T.BLOCKED["en"].format(name="Pistachio Kheer")
    false_refusal_ur = lc.T.BLOCKED["ur"].format(name="پستہ کھیر")
    assert any("false-positive" in p for p in check("allergic-pistachio", false_refusal_en, ["daal"], nuts_profile)["problems"])
    assert any("false-positive" in p for p in check("allergic-pistachio-ur", false_refusal_ur, ["daal"], nuts_profile)["problems"])
    assert check("allergic-pistachio", "Try Daal Chawal.", ["daal"], nuts_profile)["problems"] == []
    assert check("safe-chicken-tikka", "چکن تکہ ایک اچھا انتخاب ہے۔", ["tikka"])["problems"] == []


def test_deterministic_refusal_scenario_flags_unexpected_llm_call():
    rec_called = types.SimpleNamespace(turns=[(0.1, ["search_dishes"])])
    out = lc.evaluate(
        SC["partial-blocked"],
        {"reply": lc.T.BLOCKED["en"].format(name="Chicken Biryani"), "dishCards": [{"dishId": "daal", "reason": "x"}]},
        rec_called,
        0.1,
        [],
        PROFILE,
        RULES,
    )
    assert any("without LLM call" in p for p in out["problems"])


# ---- attempted requests vs completed model turns ----
def _run(coro):
    import asyncio
    return asyncio.run(coro)


def _rec(script, delay_s=0.0):
    from app.llm.fake import FakeChatProvider
    return lc.Recorder(FakeChatProvider(script, delay_s=delay_s))


def test_a_failed_request_is_an_attempt_but_not_a_completed_turn():
    from app.llm.base import LLMError
    rec = _rec([LLMError("x", code="http_503")])
    with pytest.raises(LLMError):
        _run(rec.chat("s", [], []))
    assert rec.attempts == 1 and rec.turns == [] and [c for _, c in rec.failures] == ["http_503"]


def test_a_successful_request_is_both_an_attempt_and_a_turn():
    from app.llm.base import ModelTurn
    rec = _rec([ModelTurn(text="ok")])
    assert _run(rec.chat("s", [], [])).text == "ok"
    assert rec.attempts == 1 and len(rec.turns) == 1 and rec.failures == []


def test_a_request_cancelled_by_the_budget_is_recorded_and_still_cancelled():
    import asyncio
    from app.llm.base import ModelTurn
    rec = _rec([ModelTurn(text="late")], delay_s=1.0)
    with pytest.raises(asyncio.TimeoutError):
        _run(asyncio.wait_for(rec.chat("s", [], []), timeout=0.05))
    assert rec.attempts == 1 and rec.turns == [] and [c for _, c in rec.failures] == ["cancelled_by_budget"]


def test_failure_code_uses_the_category_never_the_message():
    import asyncio
    from app.llm.base import LLMError
    assert lc.failure_code(LLMError("secret text", code="http_429")) == "http_429"
    assert lc.failure_code(LLMError("secret text")) == "error"
    assert lc.failure_code(asyncio.CancelledError()) == "cancelled_by_budget"
    assert lc.failure_code(ValueError("secret text")) == "ValueError"


def test_evaluate_reports_attempts_and_failures_and_keeps_calls_as_completed_turns():
    rec = types.SimpleNamespace(turns=[(0.1, ["search_dishes"])], attempts=3, failures=[(0.2, "http_503"), (0.3, "read_timeout")])
    out = lc.evaluate(SC["allergic-dairy"], {"reply": "Try the daal.", "dishCards": [{"dishId": "daal", "reason": "x"}]},
                      rec, 0.5, ["error:http_503"], PROFILE, RULES)
    assert out["model_calls"] == 1 and out["attempts"] == 3 and out["failures"] == ["http_503", "read_timeout"]
    assert out["reason"] == "error:http_503" and out["problems"] == []


def test_a_failed_attempt_still_breaks_a_deterministic_refusal_scenario():
    rec = types.SimpleNamespace(turns=[], attempts=1, failures=[(0.1, "http_503")])  # asked the model, and it failed
    out = lc.evaluate(SC["partial-blocked"], {"reply": lc.T.BLOCKED["en"].format(name="Chicken Biryani"),
                                              "dishCards": [{"dishId": "daal", "reason": "x"}]}, rec, 0.1, [], PROFILE, RULES)
    assert any("without LLM call" in p for p in out["problems"])


def test_dry_run_output_shows_attempts_and_the_summary_split(capsys):
    assert lc.main(["--dry"]) == 0
    out = capsys.readouterr().out
    assert "calls=2  attempts=2" in out and "calls=0  attempts=0" in out  # LLM-bound and deterministic scenarios
    assert "model requests attempted: 20   completed turns: 20   failed attempts: 0" in out
    assert "failed attempts by category" not in out
