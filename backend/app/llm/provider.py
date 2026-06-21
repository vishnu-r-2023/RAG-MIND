from __future__ import annotations

from abc import ABC, abstractmethod
from typing import AsyncIterator


class LLMProviderError(RuntimeError):
    """Raised when a configured provider cannot complete a request."""

    def __init__(self, message: str, *, kind: str, status_code: int | None = None, retryable: bool = False) -> None:
        super().__init__(message)
        self.kind = kind
        self.status_code = status_code
        self.retryable = retryable


class LLMProvider(ABC):
    """Abstract base class for all LLM providers."""

    @abstractmethod
    async def complete(self, messages: list[dict[str, str]], stream: bool = True) -> AsyncIterator[str]:
        """Generate completions for the given messages, returning an AsyncIterator of tokens."""
        pass

    @abstractmethod
    def health_check(self) -> bool:
        """Synchronously check if the provider/configured model is reachable."""
        pass


def get_provider(env: dict[str, str | None]) -> LLMProvider:
    """Return an LLMProvider instance based on the LLM_PROVIDER environment variable."""
    provider_name = env.get("LLM_PROVIDER", "ollama")
    
    if provider_name == "ollama":
        from app.llm.providers.ollama import OllamaProvider
        return OllamaProvider(env)
    elif provider_name == "openai":
        from app.llm.providers.openai import OpenAIProvider
        return OpenAIProvider(env)
    elif provider_name == "nemotron":
        from app.llm.providers.nemotron import NemotronProvider
        return NemotronProvider(env)
    elif provider_name == "mock":
        from app.llm.providers.mock import MockProvider
        return MockProvider(env)
    else:
        raise ValueError(f"Unknown LLM_PROVIDER: '{provider_name}'")
