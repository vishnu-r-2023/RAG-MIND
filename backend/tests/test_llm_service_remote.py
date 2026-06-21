from __future__ import annotations

import json
import pytest

from app.services.llm_service import LLMService


class _FakeResponse:
    def __init__(self, payload: dict[str, object]) -> None:
        self._payload = payload
        self.status_code = 200
        self.text = ""
        self.reason_phrase = ""

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict[str, object]:
        return self._payload


class _FakeStreamResponse:
    def __init__(self, lines: list[str]) -> None:
        self._lines = lines
        self.status_code = 200
        self.text = ""
        self.reason_phrase = ""

    def raise_for_status(self) -> None:
        return None

    async def aiter_lines(self):
        for line in self._lines:
            yield line

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return None


class _FakeAsyncClient:
    def __init__(self, *args, **kwargs) -> None:
        self.post_calls: list[tuple[str, dict[str, object]]] = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return None

    async def request(self, method: str, url: str, json: dict[str, object] | None = None, **kwargs):
        self.post_calls.append((url, json or {}))
        if "openai" in url:
            return _FakeResponse({"choices": [{"message": {"content": "OpenAI answer"}}]})
        return _FakeResponse({"response": "Ollama answer"})

    async def post(self, url: str, json: dict[str, object], **kwargs):
        return await self.request("POST", url, json=json, **kwargs)

    def stream(self, method: str, url: str, json: dict[str, object], **kwargs):
        if "openai" in url:
            return _FakeStreamResponse([])
        return _FakeStreamResponse([jsonlib_dump({"response": "Token one"}), jsonlib_dump({"response": "Token two"})])


def jsonlib_dump(payload: dict[str, object]) -> str:
    return json.dumps(payload)


@pytest.mark.asyncio
async def test_llm_service_ollama_and_stream(monkeypatch):
    # Clear the LLMFactory LRU cache to make sure the mock client is used
    from app.services.llm_service import LLMFactory
    LLMFactory.cache_clear()

    service = LLMService()
    service.settings.llm_provider = "ollama"
    service.settings.ollama_base_url = "http://localhost:11434"
    monkeypatch.setattr("app.services.llm_service.httpx.AsyncClient", _FakeAsyncClient)

    answer = await service.generate("Tell me something")
    assert answer == "Ollama answer"

    streamed = []
    async for token in service.stream_generate("Tell me something"):
        streamed.append(token)
    assert streamed


@pytest.mark.asyncio
async def test_llm_service_openai(monkeypatch):
    # Clear the LLMFactory LRU cache to make sure the mock client is used
    from app.services.llm_service import LLMFactory
    LLMFactory.cache_clear()

    service = LLMService()
    service.settings.llm_provider = "openai"
    service.settings.openai_api_key = "test-key"
    monkeypatch.setattr("app.services.llm_service.httpx.AsyncClient", _FakeAsyncClient)

    answer = await service.generate("Tell me something")
    assert answer == "OpenAI answer"
