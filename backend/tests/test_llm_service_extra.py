from __future__ import annotations

import pytest

from app.services.llm_service import LLMService


@pytest.mark.asyncio
async def test_llm_service_mock_stream(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    service = LLMService()
    tokens = []
    async for token in service.stream_generate("Explain the policy"):
        tokens.append(token)
    assert tokens
    assert "couldn't find" in "".join(tokens).lower()
