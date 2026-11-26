import asyncio

from app.config import settings

from .base import LLMError, LLMProvider, LLMTimeout, LLMUnavailable

ARIA_TIMEOUT_S = 3.0  # SRS 2.5, FR-FBK: no reply in 3 seconds means the rule-based fallback shows

__all__ = ["ARIA_TIMEOUT_S", "LLMError", "LLMProvider", "LLMTimeout", "LLMUnavailable", "get_provider", "generate"]


def get_provider() -> LLMProvider:
    """The one place that reads LLM_PROVIDER. Switching provider is a config change (SRS 2.5)."""
    name = settings.llm_provider.strip().lower()
    if name == "gemini":
        from .gemini import GeminiProvider
        return GeminiProvider(settings.gemini_api_key, settings.llm_model)
    if name in ("", "none"):
        raise LLMUnavailable("no LLM provider configured")
    raise LLMUnavailable(f"unknown LLM provider: {name}")


async def generate(system: str, user: str, *, provider: LLMProvider | None = None,
                   timeout_s: float = ARIA_TIMEOUT_S) -> str:
    """Ask the LLM, cancelling at the time limit. Raises an LLMError subclass on any failure."""
    p = provider or get_provider()
    try:
        return await asyncio.wait_for(p.generate(system, user), timeout=timeout_s)
    except asyncio.TimeoutError as e:
        raise LLMTimeout(f"no reply from {p.name} within {timeout_s} s") from e
