"""Gemini provider over the REST API (plain httpx, no extra SDK). Model name and key come from settings."""
import httpx

from .base import LLMError, LLMUnavailable, ModelTurn, ToolCall

_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

# HTTP statuses with their own category. Any other 4xx/5xx falls into http_4xx / http_5xx.
_KNOWN_STATUS = frozenset({400, 401, 403, 404, 429, 500, 503})


def classify_http_failure(exc: Exception) -> str:
    """A short sanitized category for a failed request. Reads only the exception type and the status code:
    never the response body, the headers or the request, so nothing about the prompt or the key can leak."""
    if isinstance(exc, httpx.HTTPStatusError):
        status = exc.response.status_code
        if status in _KNOWN_STATUS:
            return f"http_{status}"
        if 400 <= status < 500:
            return "http_4xx"
        return "http_5xx" if status >= 500 else "http_error"
    if isinstance(exc, httpx.ConnectTimeout):  # before TimeoutException: it is a subclass
        return "connect_timeout"
    if isinstance(exc, httpx.ReadTimeout):
        return "read_timeout"
    if isinstance(exc, httpx.TimeoutException):
        return "timeout"
    if isinstance(exc, httpx.ConnectError):
        return "connect_error"
    if isinstance(exc, httpx.TransportError):
        return "network_error"
    if isinstance(exc, ValueError):  # the body was not JSON
        return "invalid_response"
    return "http_error"


def normalize_model_id(model: str) -> str:
    """Accepts the id as the models list prints it ("models/<id>") as well as the bare id, and ignores stray
    whitespace. Anything else is left alone: ZAAD does not guess model names."""
    m = model.strip()
    return m[len("models/"):].strip() if m.startswith("models/") else m


class GeminiProvider:
    name = "gemini"

    def __init__(self, api_key: str, model: str, client: httpx.AsyncClient | None = None):
        key, model_id = (api_key or "").strip(), normalize_model_id(model or "")  # a pasted newline would break the header
        if not key or not model_id:
            raise LLMUnavailable("GEMINI_API_KEY and LLM_MODEL must both be set")
        self._key, self._model, self._client = key, model_id, client

    async def _post(self, body: dict) -> dict:
        """One generateContent request. Failures become LLMError with a sanitized category in `.code`."""
        headers = {"x-goog-api-key": self._key}  # header, not the URL, so the key never lands in logs
        url = _URL.format(model=self._model)
        try:
            if self._client is not None:
                r = await self._client.post(url, json=body, headers=headers)
            else:
                async with httpx.AsyncClient() as c:
                    r = await c.post(url, json=body, headers=headers)
            r.raise_for_status()
            return r.json()
        except (httpx.HTTPError, ValueError) as e:
            code = classify_http_failure(e)
            raise LLMError(f"gemini request failed: {code}", code=code) from e  # no response body, may echo the prompt

    async def generate(self, system: str, user: str) -> str:
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
        }
        data = await self._post(body)
        try:
            text = data["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError, TypeError) as e:
            raise LLMError("gemini reply had no text", code="invalid_response") from e
        if not isinstance(text, str) or not text.strip():
            raise LLMError("gemini reply was empty", code="empty_reply")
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
    data = await self._post(body)
    try:
        parts = data["candidates"][0]["content"]["parts"]
    except (KeyError, IndexError, TypeError) as e:
        raise LLMError("gemini reply had no content", code="invalid_response") from e
    text = "".join(p["text"] for p in parts if isinstance(p, dict) and isinstance(p.get("text"), str) and not p.get("thought")).strip()
    calls = []
    for p in parts:
        fc = p.get("functionCall") if isinstance(p, dict) else None
        if isinstance(fc, dict) and isinstance(fc.get("name"), str):
            args = fc.get("args")
            calls.append(ToolCall(fc["name"], args if isinstance(args, dict) else {}))
    if not text and not calls:
        raise LLMError("gemini reply was empty", code="empty_reply")
    return ModelTurn(text=text or None, tool_calls=calls, raw=parts)


GeminiProvider.chat = _chat
