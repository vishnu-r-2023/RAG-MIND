from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "AI Document Search & RAG Chatbot"
    api_v1_prefix: str = "/api"
    secret_key: str = Field(default="change-me", alias="SECRET_KEY")
    algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=60, alias="ACCESS_TOKEN_EXPIRE_MINUTES")
    database_url: str = Field(default="sqlite:///./app.db", alias="DATABASE_URL")
    chroma_persist_dir: str = Field(default="./vector_db", alias="CHROMA_PERSIST_DIR")
    upload_dir: str = Field(default="./storage/uploads", alias="UPLOAD_DIR")
    max_upload_mb: int = Field(default=20, alias="MAX_UPLOAD_MB")
    embedding_model_name: str = Field(default="sentence-transformers/all-MiniLM-L6-v2", alias="EMBEDDING_MODEL_NAME")
    llm_provider: Literal["ollama", "openai", "nemotron", "mock"] = Field(default="ollama", alias="LLM_PROVIDER")
    ollama_model: str | None = Field(default=None, alias="OLLAMA_MODEL")
    ollama_base_url: str = Field(default="http://localhost:11434", alias="OLLAMA_BASE_URL")
    openai_model: str | None = Field(default=None, alias="OPENAI_MODEL")
    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")
    nemotron_base_url: str = Field(default="https://integrate.api.nvidia.com/v1", alias="NEMOTRON_BASE_URL")
    nemotron_api_key: str | None = Field(default=None, alias="NEMOTRON_API_KEY")
    nemotron_model: str | None = Field(default=None, alias="NEMOTRON_MODEL")
    llm_allow_fallback: bool = Field(default=False, alias="LLM_ALLOW_FALLBACK")
    rag_debug: bool = Field(default=True, alias="RAG_DEBUG")
    min_chunk_tokens: int = Field(default=40, alias="MIN_CHUNK_TOKENS")
    cors_origins: list[str] = Field(default_factory=lambda: ["*"])


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached settings instance."""

    return Settings()
