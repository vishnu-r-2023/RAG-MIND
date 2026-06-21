from __future__ import annotations

import pytest
from app.llm.provider import get_provider, LLMProviderError
from app.llm.providers.mock import MockProvider
from app.llm.providers.ollama import OllamaProvider
from app.llm.providers.openai import OpenAIProvider
from app.llm.providers.nemotron import NemotronProvider


def test_factory_returns_correct_provider():
    env = {"LLM_PROVIDER": "mock"}
    provider = get_provider(env)
    assert isinstance(provider, MockProvider)

    env = {"LLM_PROVIDER": "ollama", "OLLAMA_MODEL": "llama3.1"}
    provider = get_provider(env)
    assert isinstance(provider, OllamaProvider)
    assert provider.model == "llama3.1"

    env = {"LLM_PROVIDER": "openai", "OPENAI_MODEL": "gpt-4o", "OPENAI_API_KEY": "test-key"}
    provider = get_provider(env)
    assert isinstance(provider, OpenAIProvider)
    assert provider.model == "gpt-4o"

    env = {"LLM_PROVIDER": "nemotron", "NEMOTRON_MODEL": "nemotron-3-super", "NEMOTRON_API_KEY": "test-key"}
    provider = get_provider(env)
    assert isinstance(provider, NemotronProvider)
    assert provider.model == "nemotron-3-super"


def test_factory_raises_for_unknown_provider():
    with pytest.raises(ValueError, match="Unknown LLM_PROVIDER"):
        get_provider({"LLM_PROVIDER": "unknown"})


def test_factory_raises_for_missing_model():
    with pytest.raises(ValueError, match="OLLAMA_MODEL environment variable must be set"):
        get_provider({"LLM_PROVIDER": "ollama"})

    with pytest.raises(ValueError, match="OPENAI_MODEL environment variable must be set"):
        get_provider({"LLM_PROVIDER": "openai"})

    with pytest.raises(ValueError, match="NEMOTRON_MODEL environment variable must be set"):
        get_provider({"LLM_PROVIDER": "nemotron"})


def test_ollama_cloud_model_health_check(monkeypatch):
    class FakeResponse:
        def __init__(self, status_code, json_data=None):
            self.status_code = status_code
            self._json_data = json_data or {}

        def json(self):
            return self._json_data

    # Mock tags to return 200, representing Ollama is reachable
    def mock_get(self, url, *args, **kwargs):
        if "/api/tags" in url:
            return FakeResponse(200, {"models": []})
        return FakeResponse(404)

    # Mock show to return 404, representing model is NOT pulled locally
    def mock_post(self, url, *args, **kwargs):
        return FakeResponse(404)

    import httpx
    monkeypatch.setattr(httpx.Client, "get", mock_get)
    monkeypatch.setattr(httpx.Client, "post", mock_post)

    # With a cloud model, the health check should pass (skip local show/tags check)
    provider = get_provider({"LLM_PROVIDER": "ollama", "OLLAMA_MODEL": "nemotron-3-super:cloud"})
    assert provider.health_check() is True

    # With a local model, the health check should fail because it's not pulled
    local_provider = get_provider({"LLM_PROVIDER": "ollama", "OLLAMA_MODEL": "llama3.1"})
    assert local_provider.health_check() is False


@pytest.mark.asyncio
async def test_llm_factory_lifecycle_close():
    from app.config.settings import Settings
    from app.services.llm_service import LLMFactory

    # Reset cache and registry
    LLMFactory.cache_clear()

    settings = Settings(
        llm_provider="ollama",
        ollama_model="llama3.1",
        ollama_base_url="http://localhost:11434"
    )

    provider_adapter = LLMFactory.from_settings(settings)
    assert len(LLMFactory._instances) == 1

    # Call close_all to close and clear cached adapters
    await LLMFactory.close_all()
    assert len(LLMFactory._instances) == 0
