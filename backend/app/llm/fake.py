"""Deterministic provider for tests and offline development. Never selected by default."""
import asyncio
import copy

from .base import LLMError, ModelTurn


class FakeProvider:
    name = "fake"

    def __init__(self, reply: str = "ok", delay_s: float = 0.0, error: Exception | None = None):
        self.reply, self.delay_s, self.error = reply, delay_s, error
        self.calls: list[tuple[str, str]] = []

    async def generate(self, system: str, user: str) -> str:
        self.calls.append((system, user))
        if self.delay_s:
            await asyncio.sleep(self.delay_s)
        if self.error:
            raise self.error
        return self.reply


class FakeChatProvider:
    """Scripted tool-calling provider. script: a list of ModelTurn, Exception or callable(messages) -> ModelTurn,
    returned one per chat() call. Runs out of script: raises LLMError."""
    name = "fake-chat"

    def __init__(self, script, delay_s: float = 0.0):
        self.script, self.delay_s = list(script), delay_s
        self.calls: list[dict] = []

    async def chat(self, system, messages, tools):
        self.calls.append({"system": system, "messages": copy.deepcopy(messages), "tools": tools})
        if self.delay_s:
            await asyncio.sleep(self.delay_s)
        if not self.script:
            raise LLMError("fake script is empty")
        step = self.script.pop(0)
        if isinstance(step, Exception):
            raise step
        return step(messages) if callable(step) else step
