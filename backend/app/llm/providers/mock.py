from __future__ import annotations

import asyncio
from typing import AsyncIterator

from app.llm.provider import LLMProvider


class MockProvider(LLMProvider):
    """Mock LLM provider that yields deterministic fallback answers."""

    def __init__(self, env: dict[str, str | None] | None = None) -> None:
        self.env = env or {}

    async def complete(self, messages: list[dict[str, str]], stream: bool = True) -> AsyncIterator[str]:
        # Extract the user prompt from the messages
        user_content = ""
        for message in reversed(messages):
            if message.get("role") == "user":
                user_content = message.get("content", "")
                break

        # Generate a response using the fallback engine
        from app.services.llm_service import build_fallback_answer
        answer = build_fallback_answer(user_content)

        if stream:
            # Yield token-by-token (simulate streaming)
            # Use words as tokens
            for token in answer.split():
                yield token + " "
                await asyncio.sleep(0.005)
        else:
            yield answer

    def health_check(self) -> bool:
        return True
