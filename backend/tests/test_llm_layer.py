"""LLM abstraction layer (Week 7 item, SRS 2.5, FR-FBK). No network: Gemini is tested with a mock transport."""
import asyncio
import json
import pathlib

import httpx
import pytest

from app import llm
from app.config import settings
from app.llm.base import LLMError, LLMTimeout, LLMUnavailable
from app.llm.fake import FakeProvider
from app.llm.gemini import GeminiProvider


def run(coro):
    return asyncio.run(coro)


def test_default_is_no_provider(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "none")
    with pytest.raises(LLMUnavailable):
        run(llm.generate("s", "u"))


def test_unknown_provider_is_unavailable(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "skynet")
    with pytest.raises(LLMUnavailable):
        llm.get_provider()


def test_gemini_needs_key_and_model(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "gemini")
    monkeypatch.setattr(settings, "gemini_api_key", "")
    monkeypatch.setattr(settings, "llm_model", "m")
    with pytest.raises(LLMUnavailable):
        llm.get_provider()


def test_provider_is_one_config_value(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", " Gemini ")
    monkeypatch.setattr(settings, "gemini_api_key", "k")
    monkeypatch.setattr(settings, "llm_model", "some-model")
    assert llm.get_provider().name == "gemini"


def test_reply_passes_through():
    assert run(llm.generate("sys", "hi", provider=FakeProvider("hello"))) == "hello"


def test_timeout_cancels_and_raises():
    slow = FakeProvider("late", delay_s=0.5)
    with pytest.raises(LLMTimeout):
        run(llm.generate("s", "u", provider=slow, timeout_s=0.05))


def test_provider_error_is_wrapped_by_callers_as_llm_error():
    bad = FakeProvider(error=LLMError("boom"))
    with pytest.raises(LLMError):
        run(llm.generate("s", "u", provider=bad))


def test_aria_timeout_is_three_seconds():
    assert llm.ARIA_TIMEOUT_S == 3.0


def _gemini(handler):
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return GeminiProvider("secret-key", "some-model", client=client)


def test_gemini_parses_text_and_sends_key_in_header():
    seen = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen["url"], seen["key"], seen["body"] = str(req.url), req.headers.get("x-goog-api-key"), json.loads(req.content)
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": " Try the biryani. "}]}}]})

    assert run(_gemini(handler).generate("be brief", "suggest")) == "Try the biryani."
    assert "secret-key" not in seen["url"] and seen["key"] == "secret-key"
    assert seen["body"]["systemInstruction"]["parts"][0]["text"] == "be brief"
    assert "some-model:generateContent" in seen["url"]


@pytest.mark.parametrize("response", [
    httpx.Response(500, json={}),
    httpx.Response(200, json={}),
    httpx.Response(200, json={"candidates": []}),
    httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "  "}]}}]}),
    httpx.Response(200, content=b"not json"),
])
def test_gemini_bad_replies_raise_llm_error(response):
    with pytest.raises(LLMError):
        run(_gemini(lambda req: response).generate("s", "u"))


def test_gemini_error_does_not_leak_prompt_or_key():
    def handler(req):
        return httpx.Response(401, json={"error": "bad key secret-key", "echo": "my allergy is peanuts"})

    with pytest.raises(LLMError) as e:
        run(_gemini(handler).generate("s", "my allergy is peanuts"))
    assert "secret-key" not in str(e.value) and "peanuts" not in str(e.value)


def test_llm_package_never_imports_the_guardian():
    import re
    for f in pathlib.Path(llm.__file__).parent.glob("*.py"):
        imports = re.findall(r"^\s*(?:from|import)\s+\S+", f.read_text(), re.M)
        assert not any("guardian" in line for line in imports), f.name
