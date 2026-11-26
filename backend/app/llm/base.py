"""Provider interface for the LLM layer (SRS 2.5). Every model call in the backend goes through this layer.

The Allergy Guardian never calls the LLM and this package never imports it: the LLM only phrases and
orders suggestions (plan 6.1)."""
from typing import Protocol


class LLMError(Exception):
    """Any failure to get a reply. Callers show the rule-based fallback."""


class LLMUnavailable(LLMError):
    """No provider is configured, or its key or model name is missing."""


class LLMTimeout(LLMError):
    """The reply did not arrive inside the time limit (3 seconds for ARIA, FR-FBK)."""


class LLMProvider(Protocol):
    name: str

    async def generate(self, system: str, user: str) -> str: ...
