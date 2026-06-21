from __future__ import annotations

from app.services.embedding_service import EmbeddingService


def test_embedding_service_uses_model(monkeypatch):
    service = EmbeddingService(model_name="dummy-model")

    class DummyModel:
        def encode(self, texts, normalize_embeddings=True):
            return [[float(len(text))] for text in texts]

    monkeypatch.setattr(EmbeddingService, "_load_model", lambda self: DummyModel())
    vectors = service.embed_texts(["hello", "world"])
    assert vectors == [[5.0], [5.0]]
