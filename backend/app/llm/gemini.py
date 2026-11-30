"""Gemini provider over the REST API (plain httpx, no extra SDK). Model name and key come from settings."""
import httpx

from .base import LLMError, LLMUnavailable, ModelTurn, ToolCall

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


# Gemini accepts an OpenAPI subset: no additionalProperties, exclusiveMinimum and so on. The server validates
# arguments itself, so only the parts the model needs to form a call are sent.
_TYPES = {"object": "OBJECT", "string": "STRING", "integer": "INTEGER", "number": "NUMBER", "boolean": "BOOLEAN", "array": "ARRAY"}


def to_gemini_schema(schema: dict) -> dict:
    out: dict = {"type": _TYPES[schema["type"]]}
    for k in ("description", "enum", "required"):
        if k in schema:
            out[k] = schema[k]
    if "properties" in schema:
        out["properties"] = {k: to_gemini_schema(v) for k, v in schema["properties"].items()}
    return out


def to_gemini_tools(tools: list[dict]) -> list[dict]:
    decls = []
    for t in tools:
        d = {"name": t["name"], "description": t["description"]}
        if t["parameters"].get("properties"):  # a function with no parameters must omit the field
            d["parameters"] = to_gemini_schema(t["parameters"])
        decls.append(d)
    return [{"functionDeclarations": decls}]


def to_gemini_contents(messages: list[dict]) -> list[dict]:
    contents: list[dict] = []
    for m in messages:
        role = m["role"]
        if role == "user":
            contents.append({"role": "user", "parts": [{"text": m["text"]}]})
        elif role == "model":
            turn: ModelTurn = m["turn"]
            parts = turn.raw if turn.raw else (
                ([{"text": turn.text}] if turn.text else []) + [{"functionCall": {"name": c.name, "args": c.args}} for c in turn.tool_calls])
            contents.append({"role": "model", "parts": parts})
        elif role == "tool":
            part = {"functionResponse": {"name": m["name"], "response": {"result": m["result"]}}}
            if contents and contents[-1]["role"] == "user" and contents[-1].get("_tool"):
                contents[-1]["parts"].append(part)  # all results for one model turn go in one user turn
            else:
                contents.append({"role": "user", "parts": [part], "_tool": True})
    for c in contents:
        c.pop("_tool", None)
    return contents


async def _chat(self, system: str, messages: list[dict], tools: list[dict]) -> ModelTurn:
    body = {"systemInstruction": {"parts": [{"text": system}]}, "contents": to_gemini_contents(messages),
            "tools": to_gemini_tools(tools)}
    headers = {"x-goog-api-key": self._key}
    try:
        if self._client is not None:
            r = await self._client.post(_URL.format(model=self._model), json=body, headers=headers)
        else:
            async with httpx.AsyncClient() as c:
                r = await c.post(_URL.format(model=self._model), json=body, headers=headers)
        r.raise_for_status()
        data = r.json()
    except (httpx.HTTPError, ValueError) as e:
        raise LLMError(f"gemini request failed: {type(e).__name__}") from e
    try:
        parts = data["candidates"][0]["content"]["parts"]
    except (KeyError, IndexError, TypeError) as e:
        raise LLMError("gemini reply had no content") from e
    text = "".join(p["text"] for p in parts if isinstance(p, dict) and isinstance(p.get("text"), str) and not p.get("thought")).strip()
    calls = []
    for p in parts:
        fc = p.get("functionCall") if isinstance(p, dict) else None
        if isinstance(fc, dict) and isinstance(fc.get("name"), str):
            args = fc.get("args")
            calls.append(ToolCall(fc["name"], args if isinstance(args, dict) else {}))
    if not text and not calls:
        raise LLMError("gemini reply was empty")
    return ModelTurn(text=text or None, tool_calls=calls, raw=parts)


GeminiProvider.chat = _chat
