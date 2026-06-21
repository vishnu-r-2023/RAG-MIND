from __future__ import annotations

import pytest

from app.services.llm_service import LLMService


@pytest.mark.asyncio
async def test_llm_service_mock_provider_returns_fallback(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    service = LLMService()
    answer = await service.generate("Explain leave policy")
    assert "couldn't find" in answer.lower()

    tokens = []
    async for token in service.stream("Explain leave policy"):
        tokens.append(token)
    assert tokens


@pytest.mark.asyncio
async def test_llm_service_mock_provider_answers_from_context(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    service = LLMService()
    prompt = (
        "You are an AI assistant.\n\n"
        "Context:\n"
        "[1] git.pdf - Page 1 - Score 0.90\n"
        "Git is a distributed version control system. GitHub hosts Git repositories online.\n\n"
        "Question:\n"
        "What is Git?\n"
    )

    answer = await service.generate(prompt)

    assert "distributed version control system" in answer
