from __future__ import annotations

import json
import logging
from typing import AsyncIterator
import httpx

from app.llm.provider import LLMProvider, LLMProviderError

logger = logging.getLogger(__name__)


class OllamaProvider(LLMProvider):
    """Ollama provider using the local HTTP API."""

    def __init__(self, env: dict[str, str | None]) -> None:
        self.model = env.get("OLLAMA_MODEL")
        if not self.model:
            raise ValueError("OLLAMA_MODEL environment variable must be set when using 'ollama' provider.")
        self.base_url = (env.get("OLLAMA_BASE_URL") or "http://localhost:11434").rstrip("/")

        # Resolve client class dynamically to respect test client overrides
        try:
            import app.services.llm_service as ls
            client_cls = getattr(ls, "httpx", httpx).AsyncClient
        except Exception:
            client_cls = httpx.AsyncClient

        self._client = client_cls(
            base_url=self.base_url,
            timeout=httpx.Timeout(connect=5.0, read=120.0, write=30.0, pool=5.0),
            limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
        )

    async def close(self) -> None:
        """Close the shared HTTP client."""
        await self._client.aclose()

    async def complete(self, messages: list[dict[str, str]], stream: bool = True) -> AsyncIterator[str]:
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": stream,
        }

        logger.debug(f"Ollama request  → model={self.model}  stream={stream}")

        try:
            if stream:
                async with self._client.stream("POST", f"{self.base_url}/api/chat", json=payload) as response:
                    if response.status_code != 200:
                        await response.aread()  # Read response body for details
                        response.raise_for_status()

                    logger.debug(f"Ollama response ← status=200  stream=True")
                    async for line in response.aiter_lines():
                        if not line:
                            continue
                        try:
                            data = json.loads(line)
                            token = data.get("message", {}).get("content", "") or data.get("response", "")
                            if token:
                                yield token
                        except json.JSONDecodeError:
                            continue
            else:
                response = await self._client.post(f"{self.base_url}/api/chat", json=payload)
                if response.status_code != 200:
                    response.raise_for_status()

                logger.debug(f"Ollama response ← status=200  stream=False")
                data = response.json()
                yield data.get("message", {}).get("content", "") or data.get("response", "")

        except httpx.HTTPStatusError as exc:
            provider_error = exc.response.text
            logger.error(
                f"Ollama request failed | model={self.model} | "
                f"status={exc.response.status_code} | error={provider_error}"
            )
            raise LLMProviderError(
                f"Ollama provider error ({exc.response.status_code}): {provider_error}",
                kind="ollama_error",
                status_code=exc.response.status_code
            ) from exc

        except httpx.TimeoutException as exc:
            logger.error(f"Ollama request timed out for model '{self.model}'")
            raise LLMProviderError(
                f"Ollama request timed out for model '{self.model}'. The cloud service may be temporarily unavailable.",
                kind="timeout"
            ) from exc

        except httpx.RequestError as exc:
            logger.error(f"Could not connect to Ollama at {self.base_url}: {exc}")
            raise LLMProviderError(
                f"Could not connect to Ollama at {self.base_url}: {exc}",
                kind="network_error"
            ) from exc

    def health_check(self) -> bool:
        """Verify Ollama is running and, for local models, the configured model is available."""
        from app.utils.model_utils import is_cloud_model
        try:
            with httpx.Client(timeout=5.0) as client:
                # Check status
                tags_resp = client.get(f"{self.base_url}/api/tags")
                if tags_resp.status_code != 200:
                    return False
                
                # If it's a cloud model, we only require server reachability
                if is_cloud_model(self.model):
                    return True

                show_resp = client.post(f"{self.base_url}/api/show", json={"name": self.model})
                if show_resp.status_code == 200:
                    return True
                
                # Check if model is in tags list as a fallback
                models = [m.get("name") for m in tags_resp.json().get("models", [])]
                if self.model in models or f"{self.model}:latest" in models:
                    return True
            return False
        except Exception:
            return False
