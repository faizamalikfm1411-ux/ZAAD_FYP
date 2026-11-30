"""Deterministic provider for tests and offline development. Never selected by default."""
import asyncio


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
