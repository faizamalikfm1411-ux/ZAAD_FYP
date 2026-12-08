"""Gemini failure categories: sanitized, offline (mock transport), and secret-free.

What these tests protect: callers can tell a bad key (401) from rate limiting (429), overload (503),
a missing model (404), a bad request (400), a connect or read timeout, and a malformed reply, and none
of it can leak a key, a header, a prompt or a response body."""
import asyncio

import httpx
import pytest

from app.llm.base import LLMError, LLMTimeout, LLMUnavailable, ModelTurn
from app.llm.gemini import GeminiProvider, classify_http_failure, normalize_model_id

KEY = "secret-key-123"
OK_TEXT = {"candidates": [{"content": {"parts": [{"text": "Try the kebab."}]}}]}
TOOLS = [
    {"name": "get_budget", "description": "Remaining calories today.",
     "parameters": {"type": "object", "additionalProperties": False, "properties": {}}},
]


def run(c):
    return asyncio.run(c)


def provider(handler, key=KEY, model="some-model"):
    return GeminiProvider(key, model, client=httpx.AsyncClient(transport=httpx.MockTransport(handler)))


def status_handler(status):
    return lambda req: httpx.Response(status, json={"error": {"message": "my allergy is peanuts " + KEY}})


def raising(exc):
    def handler(req):
        raise exc
    return handler


def code_of(call):
    with pytest.raises(LLMError) as e:
        run(call)
    return e.value


# ---- LLMError carries a category, plain errors stay compatible ----
def test_plain_errors_keep_their_default_category():
    assert LLMError("x").code == "error"
    assert LLMUnavailable("x").code == "unavailable"
    assert LLMTimeout("x").code == "timeout"
    assert LLMError("x", code="http_429").code == "http_429"
    assert str(LLMError("boom")) == "boom"


# ---- HTTP status categories, on both request paths ----
@pytest.mark.parametrize("status,expected", [
    (400, "http_400"), (401, "http_401"), (403, "http_403"), (404, "http_404"), (429, "http_429"),
    (500, "http_500"), (503, "http_503"), (418, "http_4xx"), (422, "http_4xx"), (502, "http_5xx"), (504, "http_5xx"),
])
def test_http_status_categories_for_text_and_tool_calls(status, expected):
    assert code_of(provider(status_handler(status)).generate("s", "u")).code == expected
    assert code_of(provider(status_handler(status)).chat("s", [{"role": "user", "text": "u"}], TOOLS)).code == expected


# ---- transport failures ----
@pytest.mark.parametrize("exc,expected", [
    (httpx.ConnectTimeout("t"), "connect_timeout"),
    (httpx.ReadTimeout("t"), "read_timeout"),
    (httpx.WriteTimeout("t"), "timeout"),
    (httpx.PoolTimeout("t"), "timeout"),
    (httpx.ConnectError("t"), "connect_error"),
    (httpx.ReadError("t"), "network_error"),
    (httpx.RemoteProtocolError("t"), "network_error"),
])
def test_transport_failure_categories(exc, expected):
    assert code_of(provider(raising(exc)).generate("s", "u")).code == expected
    assert code_of(provider(raising(exc)).chat("s", [{"role": "user", "text": "u"}], TOOLS)).code == expected


def test_classifier_reads_only_type_and_status():
    resp = httpx.Response(401, json={"error": "x"}, request=httpx.Request("POST", "https://example.invalid/"))
    assert classify_http_failure(httpx.HTTPStatusError("m", request=resp.request, response=resp)) == "http_401"
    assert classify_http_failure(ValueError("not json")) == "invalid_response"
    assert classify_http_failure(RuntimeError("other")) == "http_error"


# ---- malformed or unusable replies ----
@pytest.mark.parametrize("response,expected", [
    (httpx.Response(200, content=b"not json"), "invalid_response"),
    (httpx.Response(200, json={}), "invalid_response"),
    (httpx.Response(200, json={"candidates": []}), "invalid_response"),
    (httpx.Response(200, json=["a", "list"]), "invalid_response"),
    (httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "  "}]}}]}), "empty_reply"),
])
def test_text_reply_categories(response, expected):
    assert code_of(provider(lambda r: response).generate("s", "u")).code == expected


@pytest.mark.parametrize("response,expected", [
    (httpx.Response(200, content=b"not json"), "invalid_response"),
    (httpx.Response(200, json={}), "invalid_response"),
    (httpx.Response(200, json={"candidates": [{"content": {"parts": []}}]}), "empty_reply"),
    (httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "hmm", "thought": True}]}}]}), "empty_reply"),
])
def test_tool_reply_categories(response, expected):
    assert code_of(provider(lambda r: response).chat("s", [{"role": "user", "text": "u"}], TOOLS)).code == expected


def test_a_good_reply_still_works_after_the_refactor():
    assert run(provider(lambda r: httpx.Response(200, json=OK_TEXT)).generate("s", "u")) == "Try the kebab."
    turn = run(provider(lambda r: httpx.Response(200, json=OK_TEXT)).chat("s", [{"role": "user", "text": "u"}], TOOLS))
    assert isinstance(turn, ModelTurn) and turn.text == "Try the kebab."


# ---- nothing sensitive in the error ----
@pytest.mark.parametrize("status", [401, 429, 503])
def test_error_text_has_only_the_category(status):
    err = code_of(provider(status_handler(status)).chat("my allergy is peanuts", [{"role": "user", "text": "my allergy is peanuts"}], TOOLS))
    assert str(err) == f"gemini request failed: http_{status}"
    assert KEY not in str(err) and "peanuts" not in str(err)


# ---- model id and key normalization ----
@pytest.mark.parametrize("raw,expected", [
    ("m", "m"), (" m ", "m"), ("models/m", "m"), (" models/m ", "m"), ("models/ m ", "m"), ("models/", ""), ("", ""),
])
def test_model_id_normalization(raw, expected):
    assert normalize_model_id(raw) == expected


def test_normalized_model_builds_one_models_segment_and_key_is_stripped():
    seen = {}

    def handler(req):
        seen.update(url=str(req.url), key=req.headers.get("x-goog-api-key"))
        return httpx.Response(200, json=OK_TEXT)

    run(provider(handler, key=KEY + "\n", model="models/some-model ").generate("s", "u"))
    assert "/models/some-model:generateContent" in seen["url"] and "models/models" not in seen["url"]
    assert seen["key"] == KEY and KEY not in seen["url"]


@pytest.mark.parametrize("key,model", [("", "m"), ("k", ""), (" ", "m"), ("k", " "), ("k", "models/"), (None, "m"), ("k", None)])
def test_missing_or_blank_key_or_model_is_unavailable(key, model):
    with pytest.raises(LLMUnavailable):
        GeminiProvider(key, model)
