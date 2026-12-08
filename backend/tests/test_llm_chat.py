"""Tool calling in the LLM layer: Gemini request and reply conversion, and the scripted fake (no network)."""
import asyncio
import json

import httpx
import pytest

from app.llm.base import LLMError, ModelTurn, ToolCall
from app.llm.fake import FakeChatProvider
from app.llm.gemini import GeminiProvider, to_gemini_contents, to_gemini_schema, to_gemini_tools

TOOLS = [
    {"name": "search_dishes",
     "description": "Search the menu for dishes.",
     "parameters": {"type": "object", "additionalProperties": False, "properties": {
         "query": {"type": "string", "maxLength": 80, "description": "dish or ingredient name"},
         "category": {"type": "string", "enum": ["Pakistani Food", "Fast Food", "Desserts"]},
         "max_kcal": {"type": "number", "exclusiveMinimum": 0},
         "limit": {"type": "integer", "minimum": 1, "maximum": 5}}}},
    {"name": "check_allergy",
     "description": "Get the allergy verdict for one dish.",
     "parameters": {"type": "object", "additionalProperties": False, "required": ["dish_id"],
                    "properties": {"dish_id": {"type": "string", "maxLength": 64, "description": "dish id"}}}},
    {"name": "get_budget",
     "description": "Remaining calories today.",
     "parameters": {"type": "object", "additionalProperties": False, "properties": {}}},
]


def run(c):
    return asyncio.run(c)


def provider(handler):
    return GeminiProvider("secret-key", "some-model", client=httpx.AsyncClient(transport=httpx.MockTransport(handler)))


def reply(parts, status=200):
    return httpx.Response(status, json={"candidates": [{"content": {"parts": parts}}]})


# ---- schema conversion ----
def test_schema_is_converted_to_the_gemini_subset():
    out = to_gemini_tools(TOOLS)[0]["functionDeclarations"]
    text = json.dumps(out)
    for banned in ("additionalProperties", "exclusiveMinimum", "maxLength", '"minimum"'):
        assert banned not in text
    search = next(d for d in out if d["name"] == "search_dishes")
    assert search["parameters"]["type"] == "OBJECT" and search["parameters"]["properties"]["limit"]["type"] == "INTEGER"
    assert search["parameters"]["properties"]["category"]["enum"]
    assert next(d for d in out if d["name"] == "check_allergy")["parameters"]["required"] == ["dish_id"]


def test_a_tool_without_parameters_omits_the_field():
    budget = next(d for d in to_gemini_tools(TOOLS)[0]["functionDeclarations"] if d["name"] == "get_budget")
    assert "parameters" not in budget


def test_nested_schema():
    assert to_gemini_schema({"type": "object", "properties": {"a": {"type": "string", "description": "x"}}, "required": ["a"]}) == {
        "type": "OBJECT", "properties": {"a": {"type": "STRING", "description": "x"}}, "required": ["a"]}


# ---- history conversion ----
def test_history_groups_tool_results_into_one_user_turn_and_echoes_raw_parts():
    raw = [{"functionCall": {"name": "search_dishes", "args": {}}, "thoughtSignature": "sig"},
           {"functionCall": {"name": "get_budget", "args": {}}}]
    turn = ModelTurn(tool_calls=[ToolCall("search_dishes", {}), ToolCall("get_budget", {})], raw=raw)
    contents = to_gemini_contents([
        {"role": "user", "text": "hi"}, {"role": "model", "turn": turn},
        {"role": "tool", "name": "search_dishes", "result": {"dishes": []}},
        {"role": "tool", "name": "get_budget", "result": {"goalSet": False}}])
    assert [c["role"] for c in contents] == ["user", "model", "user"]
    assert contents[1]["parts"] == raw  # thought signatures survive
    assert [p["functionResponse"]["name"] for p in contents[2]["parts"]] == ["search_dishes", "get_budget"]
    assert all("_tool" not in c for c in contents)


def test_history_builds_parts_when_there_is_no_raw():
    contents = to_gemini_contents([{"role": "model", "turn": ModelTurn(text="ok", tool_calls=[ToolCall("get_budget", {})])}])
    assert contents[0]["parts"] == [{"text": "ok"}, {"functionCall": {"name": "get_budget", "args": {}}}]


# ---- chat() ----
def test_chat_sends_key_in_header_and_parses_text():
    seen = {}

    def handler(req):
        seen.update(url=str(req.url), key=req.headers.get("x-goog-api-key"), body=json.loads(req.content))
        return reply([{"text": " Try the kebab. "}])

    turn = run(provider(handler).chat("sys", [{"role": "user", "text": "hi"}], TOOLS))
    assert turn.text == "Try the kebab." and turn.tool_calls == []
    assert "secret-key" not in seen["url"] and seen["key"] == "secret-key"
    assert seen["body"]["systemInstruction"]["parts"][0]["text"] == "sys"
    assert seen["body"]["tools"][0]["functionDeclarations"]


def test_chat_parses_function_calls_and_ignores_thoughts():
    turn = run(provider(lambda r: reply([{"text": "thinking", "thought": True},
                                          {"functionCall": {"name": "check_allergy", "args": {"dish_id": "d1"}}}])).chat("s", [], TOOLS))
    assert turn.text is None and turn.tool_calls == [ToolCall("check_allergy", {"dish_id": "d1"})]
    assert turn.raw[1]["functionCall"]["name"] == "check_allergy"


def test_chat_call_with_missing_or_bad_args_becomes_empty_args():
    turn = run(provider(lambda r: reply([{"functionCall": {"name": "get_budget"}}, {"functionCall": {"name": "x", "args": "nope"}}])).chat("s", [], TOOLS))
    assert [c.args for c in turn.tool_calls] == [{}, {}]


@pytest.mark.parametrize("response", [
    httpx.Response(500, json={}), httpx.Response(200, json={}), httpx.Response(200, json={"candidates": []}),
    reply([]), reply([{"text": "  "}]), reply([{"text": "t", "thought": True}]), httpx.Response(200, content=b"not json")])
def test_chat_bad_replies_raise_llm_error(response):
    with pytest.raises(LLMError):
        run(provider(lambda r: response).chat("s", [{"role": "user", "text": "u"}], TOOLS))


def test_chat_errors_do_not_leak_the_prompt_or_key():
    def handler(r):
        return httpx.Response(401, json={"error": "bad key secret-key", "echo": "my allergy is peanuts"})

    with pytest.raises(LLMError) as e:
        run(provider(handler).chat("s", [{"role": "user", "text": "my allergy is peanuts"}], TOOLS))
    assert "secret-key" not in str(e.value) and "peanuts" not in str(e.value)


# ---- fake ----
def test_fake_chat_plays_its_script_then_fails():
    p = FakeChatProvider([ModelTurn(text="a"), lambda m: ModelTurn(text=f"saw {len(m)}"), LLMError("boom")])
    assert run(p.chat("s", [{"role": "user", "text": "x"}], [])).text == "a"
    assert run(p.chat("s", [{"role": "user", "text": "x"}], [])).text == "saw 1"
    with pytest.raises(LLMError):
        run(p.chat("s", [], []))
    with pytest.raises(LLMError):
        run(p.chat("s", [], []))
    assert len(p.calls) == 4
