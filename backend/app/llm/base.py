"""Provider interface for the LLM layer (SRS 2.5). Every model call in the backend goes through this layer.

The Allergy Guardian never calls the LLM and this package never imports it: the LLM only phrases and
orders suggestions (plan 6.1)."""
from dataclasses import dataclass, field
from typing import Any, Protocol


class LLMError(Exception):
    """Any failure to get a reply. Callers show the rule-based fallback.

    `code` is a short sanitized category for the silent fallback log (http_401, http_429, http_503, connect_timeout,
    read_timeout, connect_error, network_error, invalid_response, empty_reply, ...). It never carries a response body,
    a header, a prompt or a key. Plain LLMError("...") keeps working and has code "error"."""
    code = "error"

    def __init__(self, message: str = "", code: str | None = None):
        super().__init__(message)
        if code:
            self.code = code


class LLMUnavailable(LLMError):
    """No provider is configured, or its key or model name is missing."""
    code = "unavailable"


class LLMTimeout(LLMError):
    """The reply did not arrive inside the time limit (3 seconds for ARIA, FR-FBK)."""
    code = "timeout"


class LLMProvider(Protocol):
    name: str

    async def generate(self, system: str, user: str) -> str: ...


@dataclass(frozen=True)
class ToolCall:
    name: str
    args: dict


@dataclass
class ModelTurn:
    """One reply from the model: text, tool calls, or both. `raw` is what the provider needs echoed back next turn
    (for example Gemini thought signatures). It is opaque to callers."""
    text: str | None = None
    tool_calls: list[ToolCall] = field(default_factory=list)
    raw: Any = None


class ChatProvider(Protocol):
    """Providers that support tool calling. messages are dicts:
    {"role": "user", "text": str} | {"role": "model", "turn": ModelTurn} | {"role": "tool", "name": str, "result": dict}"""
    name: str

    async def chat(self, system: str, messages: list[dict], tools: list[dict]) -> ModelTurn: ...
