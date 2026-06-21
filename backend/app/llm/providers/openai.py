from __future__ import annotations

import json
from typing import AsyncIterator
import httpx

from app.llm.provider import LLMProvider, LLMProviderError


class OpenAIProvider(LLMProvider):
    """OpenAI provider using the standard chat completions HTTP API."""

    def __init__(self, env: dict[str, str | None]) -> None:
        self.model = env.get("OPENAI_MODEL")
        if not self.model:
            raise ValueError("OPENAI_MODEL environment variable must be set when using 'openai' provider.")
        self.api_key = env.get("OPENAI_API_KEY")
        self.base_url = "https://api.openai.com/v1"

    def _headers(self) -> dict[str, str]:
        if not self.api_key:
            raise LLMProviderError("OpenAI API key is missing. Set OPENAI_API_KEY.", kind="authentication_error")
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    async def complete(self, messages: list[dict[str, str]], stream: bool = True) -> AsyncIterator[str]:
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": stream,
        }

        # Resolve client class dynamically to respect test client overrides
        try:
            import app.services.llm_service as ls
            client_cls = getattr(ls, "httpx", httpx).AsyncClient
        except Exception:
            client_cls = httpx.AsyncClient

        timeout = httpx.Timeout(60.0)
        async with client_cls(timeout=timeout) as client:
            try:
                if stream:
                    async with client.stream("POST", f"{self.base_url}/chat/completions", headers=self._headers(), json=payload) as response:
                        if response.status_code != 200:
                            # Try to parse the error message
                            await response.aread()
                            try:
                                err_msg = response.json().get("error", {}).get("message", "Request failed")
                            except Exception:
                                err_msg = response.text
                            raise LLMProviderError(f"OpenAI completion request failed ({response.status_code}): {err_msg}", kind="openai_error")
                        
                        async for line in response.aiter_lines():
                            cleaned = line.strip()
                            if not cleaned:
                                continue
                            if cleaned.startswith("data:"):
                                cleaned = cleaned[5:].strip()
                            if cleaned == "[DONE]":
                                break
                            try:
                                data = json.loads(cleaned)
                                choices = data.get("choices", [])
                                if choices:
                                    delta = choices[0].get("delta", {})
                                    content = delta.get("content", "")
                                    if content:
                                        yield content
                            except json.JSONDecodeError:
                                continue
                else:
                    response = await client.post(f"{self.base_url}/chat/completions", headers=self._headers(), json=payload)
                    if response.status_code != 200:
                        try:
                            err_msg = response.json().get("error", {}).get("message", "Request failed")
                        except Exception:
                            err_msg = response.text
                        raise LLMProviderError(f"OpenAI completion request failed ({response.status_code}): {err_msg}", kind="openai_error")
                    data = response.json()
                    choices = data.get("choices", [])
                    if choices:
                        yield choices[0].get("message", {}).get("content", "")
            except httpx.RequestError as exc:
                raise LLMProviderError(f"Network error communicating with OpenAI: {exc}", kind="network_error") from exc

    def health_check(self) -> bool:
        """Verify OpenAI credentials and endpoint reachability."""
        if not self.api_key:
            return False
        try:
            with httpx.Client(timeout=5.0) as client:
                # Query the model details to verify access
                response = client.get(f"{self.base_url}/models/{self.model}", headers=self._headers())
                if response.status_code == 200:
                    return True
                # Fallback check models list
                list_response = client.get(f"{self.base_url}/models", headers=self._headers())
                if list_response.status_code == 200:
                    models = [m.get("id") for m in list_response.json().get("data", [])]
                    if self.model in models:
                        return True
            return False
        except Exception:
            return False
