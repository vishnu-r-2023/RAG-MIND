from __future__ import annotations

import asyncio
import json
import logging
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from functools import lru_cache
from threading import Lock
from typing import AsyncIterator

import httpx

from app.config.settings import Settings, get_settings
from app.services.chunk_utils import extract_substantive_passage, is_boilerplate_chunk

logger = logging.getLogger(__name__)

NOT_FOUND_MESSAGE = "I couldn't find that information in the uploaded documents."


@dataclass(frozen=True, slots=True)
class _ContextBlock:
    """Parsed context snippet with its source label."""

    source: str
    text: str


@dataclass(frozen=True, slots=True)
class _FactoryKey:
    """Cache key for provider instances."""

    provider: str
    ollama_model: str
    ollama_base_url: str
    openai_model: str
    openai_api_key: str | None
    nemotron_model: str
    nemotron_base_url: str
    nemotron_api_key: str | None
    http_client_factory_id: int


from app.llm.provider import LLMProvider, LLMProviderError


class BaseLLMProvider(ABC):
    """Common interface for all LLM providers."""

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        *,
        system_prompt: str | None = None,
        user_prompt: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> str:
        """Generate a full response."""

    @abstractmethod
    async def stream_generate(
        self,
        prompt: str,
        *,
        system_prompt: str | None = None,
        user_prompt: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> AsyncIterator[str]:
        """Stream a response token-by-token."""

    async def stream(self, prompt: str, **kwargs) -> AsyncIterator[str]:
        """Compatibility alias for older callers."""

        async for token in self.stream_generate(prompt, **kwargs):
            yield token


class _HTTPProviderBase(BaseLLMProvider):
    """Shared HTTP transport, retry, and error handling."""

    request_timeout_seconds = 60.0
    max_retries = 3
    backoff_seconds = 0.5

    def __init__(self) -> None:
        self._client: httpx.AsyncClient | None = None
        self._client_lock = Lock()

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            with self._client_lock:
                if self._client is None:
                    self._client = httpx.AsyncClient(timeout=httpx.Timeout(self.request_timeout_seconds))
        return self._client

    @staticmethod
    def _retry_delay(attempt: int) -> float:
        return min(_HTTPProviderBase.backoff_seconds * (2 ** (attempt - 1)), 4.0)

    @staticmethod
    def _extract_error_message(response: httpx.Response) -> str:
        try:
            payload = response.json()
        except Exception:
            return response.text.strip() or response.reason_phrase or "Request failed"

        if isinstance(payload, dict):
            error = payload.get("error")
            if isinstance(error, dict):
                for field in ("message", "type", "code"):
                    value = error.get(field)
                    if value:
                        return str(value)
            for field in ("message", "detail", "error"):
                value = payload.get(field)
                if value:
                    return str(value)

        return response.text.strip() or response.reason_phrase or "Request failed"

    @staticmethod
    def _status_error(response: httpx.Response) -> LLMProviderError | None:
        status = response.status_code
        message = _HTTPProviderBase._extract_error_message(response)
        if status in (401, 403):
            return LLMProviderError(message, kind="authentication_error", status_code=status)
        if status == 404:
            return LLMProviderError(message, kind="model_not_found", status_code=status)
        if status == 429:
            return LLMProviderError(message, kind="rate_limited", status_code=status, retryable=True)
        if 500 <= status < 600:
            return LLMProviderError(message, kind="provider_unavailable", status_code=status, retryable=True)
        if 400 <= status < 500:
            return LLMProviderError(message, kind="request_rejected", status_code=status)
        return None

    async def _request_json(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        payload: dict[str, object],
    ) -> dict[str, object]:
        last_error: Exception | None = None
        for attempt in range(1, self.max_retries + 1):
            try:
                response = await self._get_client().request(method, url, headers=headers, json=payload)
                status_error = self._status_error(response)
                if status_error is not None:
                    if status_error.retryable and attempt < self.max_retries:
                        await asyncio.sleep(self._retry_delay(attempt))
                        last_error = status_error
                        continue
                    raise status_error
                data = response.json()
                if not isinstance(data, dict):
                    raise LLMProviderError("Invalid response payload", kind="invalid_response")
                return data
            except httpx.TimeoutException as exc:
                last_error = exc
                if attempt < self.max_retries:
                    await asyncio.sleep(self._retry_delay(attempt))
                    continue
                raise LLMProviderError("Request timed out", kind="timeout", retryable=True) from exc
            except httpx.RequestError as exc:
                last_error = exc
                if attempt < self.max_retries:
                    await asyncio.sleep(self._retry_delay(attempt))
                    continue
                raise LLMProviderError("Network failure", kind="network_error", retryable=True) from exc
            except LLMProviderError as exc:
                last_error = exc
                if exc.retryable and attempt < self.max_retries:
                    await asyncio.sleep(self._retry_delay(attempt))
                    continue
                raise
            except Exception as exc:
                last_error = exc
                raise LLMProviderError("Invalid response payload", kind="invalid_response") from exc

        if isinstance(last_error, LLMProviderError):
            raise last_error
        raise LLMProviderError("Request failed", kind="provider_error")

    async def _stream_response_lines(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        payload: dict[str, object],
    ) -> AsyncIterator[str]:
        for attempt in range(1, self.max_retries + 1):
            emitted_anything = False
            try:
                async with self._get_client().stream(method, url, headers=headers, json=payload) as response:
                    status_error = self._status_error(response)
                    if status_error is not None:
                        if status_error.retryable and attempt < self.max_retries:
                            await asyncio.sleep(self._retry_delay(attempt))
                            continue
                        raise status_error

                    async for line in response.aiter_lines():
                        if not line:
                            continue
                        emitted_anything = True
                        yield line
                return
            except LLMProviderError as exc:
                if exc.retryable and attempt < self.max_retries and not emitted_anything:
                    await asyncio.sleep(self._retry_delay(attempt))
                    continue
                raise
            except httpx.TimeoutException as exc:
                if attempt < self.max_retries and not emitted_anything:
                    await asyncio.sleep(self._retry_delay(attempt))
                    continue
                raise LLMProviderError("Streaming request timed out", kind="timeout", retryable=True) from exc
            except httpx.RequestError as exc:
                if attempt < self.max_retries and not emitted_anything:
                    await asyncio.sleep(self._retry_delay(attempt))
                    continue
                raise LLMProviderError("Streaming network failure", kind="network_error", retryable=True) from exc


class LLMProviderAdapter(BaseLLMProvider):
    """Adapter to make the new LLMProvider behave like the old BaseLLMProvider."""

    def __init__(self, provider: LLMProvider) -> None:
        self.provider = provider

    async def generate(
        self,
        prompt: str,
        *,
        system_prompt: str | None = None,
        user_prompt: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> str:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": user_prompt if user_prompt is not None else prompt})

        tokens = []
        async for token in self.provider.complete(messages, stream=False):
            tokens.append(token)
        return "".join(tokens)

    async def stream_generate(
        self,
        prompt: str,
        *,
        system_prompt: str | None = None,
        user_prompt: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> AsyncIterator[str]:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": user_prompt if user_prompt is not None else prompt})

        async for token in self.provider.complete(messages, stream=True):
            yield token


class LLMFactory:
    """Create cached provider instances from application settings."""

    _instances: list[BaseLLMProvider] = []

    @classmethod
    def from_settings(cls, settings: Settings) -> BaseLLMProvider:
        key = _FactoryKey(
            provider=settings.llm_provider,
            ollama_model=settings.ollama_model or "",
            ollama_base_url=settings.ollama_base_url,
            openai_model=settings.openai_model or "",
            openai_api_key=settings.openai_api_key,
            nemotron_model=settings.nemotron_model or "",
            nemotron_base_url=settings.nemotron_base_url,
            nemotron_api_key=settings.nemotron_api_key,
            http_client_factory_id=id(httpx.AsyncClient),
        )
        return cls._from_key(key)

    @staticmethod
    @lru_cache(maxsize=16)
    def _from_key(key: _FactoryKey) -> BaseLLMProvider:
        from app.llm.provider import get_provider
        env = {
            "LLM_PROVIDER": key.provider,
            "OLLAMA_MODEL": key.ollama_model,
            "OLLAMA_BASE_URL": key.ollama_base_url,
            "OPENAI_MODEL": key.openai_model,
            "OPENAI_API_KEY": key.openai_api_key,
            "NEMOTRON_MODEL": key.nemotron_model,
            "NEMOTRON_BASE_URL": key.nemotron_base_url,
            "NEMOTRON_API_KEY": key.nemotron_api_key,
        }
        provider = get_provider(env)
        adapter = LLMProviderAdapter(provider)
        LLMFactory._instances.append(adapter)
        return adapter

    @classmethod
    async def close_all(cls) -> None:
        """Close all cached provider connections."""
        for adapter in cls._instances:
            if hasattr(adapter, "provider"):
                provider = getattr(adapter, "provider")
                if hasattr(provider, "close"):
                    try:
                        await provider.close()
                    except Exception:
                        pass
        cls._instances.clear()
        cls.cache_clear()

    @staticmethod
    def cache_clear() -> None:
        """Clear cached provider instances."""
        LLMFactory._instances.clear()
        LLMFactory._from_key.cache_clear()


class LLMService(BaseLLMProvider):
    """Compatibility wrapper that delegates to the cached provider factory."""

    NOT_FOUND = NOT_FOUND_MESSAGE

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    @property
    def provider(self) -> BaseLLMProvider:
        return LLMFactory.from_settings(self.settings)

    async def generate(
        self,
        prompt: str,
        *,
        system_prompt: str | None = None,
        user_prompt: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> str:
        import time

        full_prompt = _compose_full_prompt(prompt, system_prompt=system_prompt, user_prompt=user_prompt)
        if self.settings.rag_debug:
            logger.info(
                "\n%s\nPROMPT SENT TO LLM\n%s\n\n%s",
                "=" * 25,
                "=" * 25,
                full_prompt,
            )

        started = time.perf_counter()
        try:
            answer = await self.provider.generate(
                prompt,
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            latency_ms = (time.perf_counter() - started) * 1000
            if self.settings.rag_debug:
                logger.info(
                    "\n%s\nRAW LLM RESPONSE (%.0f ms, provider=%s, model=%s)\n%s\n\n%s",
                    "=" * 25,
                    latency_ms,
                    self.settings.llm_provider,
                    _active_model_name(self.settings),
                    "=" * 25,
                    answer,
                )

            if not answer.strip():
                message = f"LLM returned an empty response (provider={self.settings.llm_provider})"
                logger.error(message)
                if self.settings.llm_allow_fallback:
                    answer = build_fallback_answer(full_prompt)
                else:
                    raise LLMProviderError(message, kind="empty_response")

            if self.settings.rag_debug:
                logger.info(
                    "\n%s\nFINAL RESPONSE RETURNED\n%s\n\n%s",
                    "=" * 25,
                    "=" * 25,
                    answer,
                )
            return answer
        except LLMProviderError as exc:
            logger.warning(
                "llm_provider_generate_failed",
                extra={"provider": self.settings.llm_provider, "kind": exc.kind, "status_code": exc.status_code},
            )
            if self.settings.llm_allow_fallback:
                fallback = build_fallback_answer(full_prompt)
                if self.settings.rag_debug:
                    logger.info(
                        "\n%s\nFINAL RESPONSE RETURNED (FALLBACK)\n%s\n\n%s",
                        "=" * 25,
                        "=" * 25,
                        fallback,
                    )
                return fallback
            raise
        except Exception:
            logger.exception("llm_provider_generate_unhandled", extra={"provider": self.settings.llm_provider})
            if self.settings.llm_allow_fallback:
                fallback = build_fallback_answer(full_prompt)
                if self.settings.rag_debug:
                    logger.info(
                        "\n%s\nFINAL RESPONSE RETURNED (FALLBACK)\n%s\n\n%s",
                        "=" * 25,
                        "=" * 25,
                        fallback,
                    )
                return fallback
            raise

    async def stream_generate(
        self,
        prompt: str,
        *,
        system_prompt: str | None = None,
        user_prompt: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> AsyncIterator[str]:
        full_prompt = _compose_full_prompt(prompt, system_prompt=system_prompt, user_prompt=user_prompt)
        emitted_anything = False
        try:
            async for token in self.provider.stream_generate(
                prompt,
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                temperature=temperature,
                max_tokens=max_tokens,
            ):
                emitted_anything = True
                yield token
            if not emitted_anything:
                message = f"LLM stream returned no tokens (provider={self.settings.llm_provider})"
                logger.error(message)
                if self.settings.llm_allow_fallback:
                    async for token in _fallback_tokens(full_prompt):
                        yield token
                else:
                    raise LLMProviderError(message, kind="empty_response")
        except LLMProviderError as exc:
            logger.warning(
                "llm_provider_stream_failed",
                extra={"provider": self.settings.llm_provider, "kind": exc.kind, "status_code": exc.status_code},
            )
            if self.settings.llm_allow_fallback and not emitted_anything:
                async for token in _fallback_tokens(full_prompt):
                    yield token
            elif not self.settings.llm_allow_fallback:
                raise
        except Exception:
            logger.exception("llm_provider_stream_unhandled", extra={"provider": self.settings.llm_provider})
            if self.settings.llm_allow_fallback and not emitted_anything:
                async for token in _fallback_tokens(full_prompt):
                    yield token
            elif not self.settings.llm_allow_fallback:
                raise

    async def stream(self, prompt: str, **kwargs) -> AsyncIterator[str]:
        async for token in self.stream_generate(prompt, **kwargs):
            yield token


def build_fallback_answer(prompt: str) -> str:
    context = extract_context(prompt)
    if not context or context == "No retrieved context.":
        return NOT_FOUND_MESSAGE

    question = extract_question(prompt)
    terms = query_terms(question)
    blocks = extract_context_blocks(context)
    if not blocks:
        return NOT_FOUND_MESSAGE

    ranked = sorted(blocks, key=lambda block: block_score(block.text, terms, question), reverse=True)
    ranked = [block for block in ranked if not is_boilerplate_chunk(block.text)]
    selected = [block for block in ranked if block_score(block.text, terms, question) > 0][:2]
    if not selected and ranked:
        selected = ranked[:1]
    if not selected:
        return NOT_FOUND_MESSAGE

    answer = compose_answer(selected)
    if not answer:
        return NOT_FOUND_MESSAGE

    sources = format_sources(selected)
    if sources:
        return f"{answer}\n\nSources:\n{sources}"
    return answer


async def _fallback_tokens(prompt: str) -> AsyncIterator[str]:
    for token in build_fallback_answer(prompt).split():
        yield token + " "


def extract_context(prompt: str) -> str:
    match = re.search(r"(?:Retrieved Context|Context):\n(?P<context>.*?)(?:\n\nQuestion:\n|\nQuestion:\n|\Z)", prompt, flags=re.S)
    return match.group("context").strip() if match else ""


def extract_question(prompt: str) -> str:
    match = re.search(r"Question:\n(?P<question>.*)", prompt, flags=re.S)
    return match.group("question").strip() if match else ""


def extract_context_blocks(context: str) -> list[_ContextBlock]:
    blocks: list[_ContextBlock] = []
    pattern = re.compile(r"(?ms)^\[(?P<index>\d+)\]\s*(?P<header>[^\n]+)\n(?P<body>.*?)(?=^\[\d+\]\s*[^\n]+\n|\Z)")
    matches = list(pattern.finditer(context.strip()))
    if matches:
        for match in matches:
            blocks.append(_ContextBlock(source=match.group("header").strip(), text=match.group("body").strip()))
        return blocks

    for section in re.split(r"\n{2,}", context.strip()):
        cleaned = section.strip()
        if not cleaned:
            continue
        lines = cleaned.splitlines()
        if len(lines) == 1:
            blocks.append(_ContextBlock(source="Uploaded documents", text=lines[0].strip()))
            continue
        blocks.append(_ContextBlock(source=lines[0].strip(), text="\n".join(line.strip() for line in lines[1:] if line.strip())))
    return [block for block in blocks if block.text]


def query_terms(query: str) -> list[str]:
    stopwords = {"a", "an", "and", "are", "about", "for", "in", "is", "it", "of", "on", "or", "tell", "the", "then", "to", "what", "you"}
    return [term for term in re.findall(r"[a-zA-Z0-9][a-zA-Z0-9+#.-]*", query.lower()) if len(term) > 1 and term not in stopwords]


def block_score(text: str, terms: list[str], question: str) -> float:
    lowered = text.lower()
    score = float(sum(lowered.count(term) for term in terms))
    if question and question.strip().lower() in lowered:
        score += 1.5
    if terms:
        joined_terms = " ".join(terms[:3])
        if joined_terms and joined_terms in lowered:
            score += 1.0
    return score


def compose_answer(blocks: list[_ContextBlock]) -> str:
    snippets: list[str] = []
    for block in blocks:
        if is_boilerplate_chunk(block.text):
            continue
        snippet = extract_substantive_passage(block.text)
        if snippet and snippet not in snippets:
            snippets.append(snippet)
    if not snippets:
        return ""
    return " ".join(snippets[:2])


def format_sources(blocks: list[_ContextBlock]) -> str:
    sources: list[str] = []
    seen: set[tuple[str, int | None]] = set()
    for block in blocks:
        filename, page = parse_source_label(block.source)
        key = (filename, page)
        if key in seen:
            continue
        seen.add(key)
        if page is None:
            sources.append(f"• {filename}")
        else:
            sources.append(f"• {filename} (Page {page})")
    return "\n".join(sources) if sources else ""


def parse_source_label(source: str) -> tuple[str, int | None]:
    cleaned = re.sub(r"^\[\d+\]\s*", "", source).strip()
    page_match = re.search(r"Page\s*(?P<page>\d+)", cleaned, flags=re.I)
    page = int(page_match.group("page")) if page_match else None
    filename = cleaned
    for separator in (" | Page ", " - Page "):
        if separator in filename:
            filename = filename.split(separator, 1)[0].strip()
            break
    for separator in (" | Score ", " - Score "):
        if separator in filename:
            filename = filename.split(separator, 1)[0].strip()
            break
    return filename or "Uploaded documents", page


def confidence_label(blocks: list[_ContextBlock], terms: list[str], question: str) -> str:
    if not blocks:
        return "Low"
    best_score = max(block_score(block.text, terms, question) for block in blocks)
    coverage = 0.0
    if terms:
        hits = sum(1 for term in terms if any(term in block.text.lower() for block in blocks))
        coverage = hits / len(terms)
    if best_score >= 2.5 or coverage >= 0.75:
        return "High"
    if best_score >= 1.0 or coverage >= 0.4:
        return "Medium"
    return "Low"


def first_sentences(passage: str, limit: int = 2) -> str:
    sentences = re.split(r"(?<=[.!?])\s+", passage)
    selected = [sentence.strip() for sentence in sentences if sentence.strip()][:limit]
    return " ".join(selected)


def _compose_full_prompt(
    prompt: str,
    *,
    system_prompt: str | None = None,
    user_prompt: str | None = None,
) -> str:
    if system_prompt is None and user_prompt is None:
        return prompt
    sections: list[str] = []
    if system_prompt:
        sections.append(f"System:\n{system_prompt}")
    sections.append(f"User:\n{user_prompt if user_prompt is not None else prompt}")
    if prompt and user_prompt is not None and prompt != user_prompt:
        sections.append(f"Prompt:\n{prompt}")
    return "\n\n".join(sections)


def _active_model_name(settings: Settings) -> str:
    if settings.llm_provider == "ollama":
        return settings.ollama_model
    if settings.llm_provider == "openai":
        return settings.openai_model
    if settings.llm_provider == "nemotron":
        return settings.nemotron_model
    return settings.llm_provider
