from __future__ import annotations

import pytest

from app.services.llm_service import LLMProviderError, LLMService, build_fallback_answer, compose_answer, extract_context_blocks
from app.services.llm_service import _ContextBlock


def test_compose_answer_does_not_echo_table_of_contents():
    blocks = [
        _ContextBlock(
            source="business.pdf | Page 1",
            text="Contents\nObjectives\nIntroduction\n1.1 Overview",
        ),
        _ContextBlock(
            source="business.pdf | Page 5",
            text=(
                "Business Analytics is the process of collecting, analyzing, and interpreting data "
                "to help organizations make informed business decisions."
            ),
        ),
    ]

    answer = compose_answer(blocks)

    assert "Contents" not in answer
    assert "Business Analytics is the process" in answer
    assert not answer.startswith("Based on the uploaded documents:")


def test_build_fallback_answer_uses_substantive_chunks_only():
    prompt = (
        "Retrieved Context:\n"
        "[1] business.pdf | Page 1 | Score 0.93\n"
        "Contents\nObjectives\nIntroduction\n\n"
        "[2] business.pdf | Page 5 | Score 0.90\n"
        "Business Analytics is the process of collecting, analyzing, and interpreting data.\n\n"
        "Question:\n"
        "What is Business Analytics?\n"
    )

    answer = build_fallback_answer(prompt)

    assert "Contents" not in answer
    assert "Business Analytics is the process" in answer


@pytest.mark.asyncio
async def test_llm_service_raises_when_empty_and_fallback_disabled(monkeypatch):
    class EmptyProvider:
        async def generate(self, prompt, **kwargs):
            return ""

        async def stream_generate(self, prompt, **kwargs):
            if False:
                yield ""

    monkeypatch.setenv("LLM_ALLOW_FALLBACK", "false")
    service = LLMService()
    service.settings.llm_allow_fallback = False
    service.settings.rag_debug = False
    monkeypatch.setattr(type(service), "provider", property(lambda self: EmptyProvider()))

    with pytest.raises(LLMProviderError):
        await service.generate("Question only")
