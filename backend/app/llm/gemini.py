"""Gemini provider over the REST API (plain httpx, no extra SDK). Model name and key come from settings."""
import httpx

from .base import LLMError, LLMUnavailable

_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


class GeminiProvider:
    name = "gemini"

    def __init__(self, api_key: str, model: str, client: httpx.AsyncClient | None = None):
        if not api_key or not model:
            raise LLMUnavailable("GEMINI_API_KEY and LLM_MODEL must both be set")
        self._key, self._model, self._client = api_key, model, client

    async def generate(self, system: str, user: str) -> str:
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
        }
        headers = {"x-goog-api-key": self._key}  # header, not the URL, so the key never lands in logs
        try:
            if self._client is not None:
                r = await self._client.post(_URL.format(model=self._model), json=body, headers=headers)
            else:
                async with httpx.AsyncClient() as c:
                    r = await c.post(_URL.format(model=self._model), json=body, headers=headers)
            r.raise_for_status()
            data = r.json()
        except (httpx.HTTPError, ValueError) as e:
            raise LLMError(f"gemini request failed: {type(e).__name__}") from e  # no response body, may echo the prompt
        try:
            text = data["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError, TypeError) as e:
            raise LLMError("gemini reply had no text") from e
        if not isinstance(text, str) or not text.strip():
            raise LLMError("gemini reply was empty")
        return text.strip()
