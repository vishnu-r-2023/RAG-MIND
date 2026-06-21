from __future__ import annotations

from functools import lru_cache
from threading import Lock
from hashlib import sha256
from typing import Any

from app.config.settings import get_settings


class EmbeddingService:
    """Sentence-transformers embedding service with lazy singleton loading."""

    def __init__(self, model_name: str | None = None) -> None:
        self.model_name = model_name or get_settings().embedding_model_name
        self._model = None
        self._lock = Lock()
        self._device = self._resolve_device()

    def _resolve_device(self) -> str:
        try:
            import torch

            return "cuda" if torch.cuda.is_available() else "cpu"
        except Exception:
            return "cpu"

    def load_model(self) -> Any:
        """Load the embedding model once and cache it."""

        if self._model is None:
            with self._lock:
                if self._model is None:
                    try:
                        from sentence_transformers import SentenceTransformer

                        self._model = SentenceTransformer(self.model_name, device=self._device)
                    except Exception:
                        self._model = None
        return self._model

    def _load_model(self) -> Any:
        """Compatibility alias for existing callers."""

        return self.load_model()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Generate embeddings for multiple texts."""

        model = self._load_model()
        if model is None:
            return [self._fallback_embedding(text) for text in texts]
        embeddings = model.encode(texts, normalize_embeddings=True)
        normalized_embeddings: list[list[float]] = []
        for embedding in embeddings:
            if hasattr(embedding, "tolist"):
                normalized_embeddings.append(embedding.tolist())
            else:
                normalized_embeddings.append([float(value) for value in embedding])
        return normalized_embeddings

    def embed_query(self, text: str) -> list[float]:
        """Generate a single query embedding."""

        return self.embed_documents([text])[0]

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Compatibility alias for existing callers."""

        return self.embed_documents(texts)

    @staticmethod
    def _fallback_embedding(text: str, dimensions: int = 16) -> list[float]:
        digest = sha256(text.encode("utf-8", errors="ignore")).digest()
        values = [digest[index % len(digest)] / 255.0 for index in range(dimensions)]
        return values


@lru_cache(maxsize=1)
def get_embedding_service() -> EmbeddingService:
    """Return a cached embedding service."""

    return EmbeddingService()
