from __future__ import annotations

from app.services.vector_service import VectorRecord, VectorService


def test_vector_service_normalizes_search_result(monkeypatch):
    service = VectorService(persist_dir="./vector_db_test")

    class DummyCollection:
        def query(self, query_embeddings, n_results, include):
            return {
                "ids": [["id-1"]],
                "documents": [["chunk text"]],
                "metadatas": [[{"document_id": 1, "filename": "file.txt", "page_number": 2}]],
                "distances": [[0.2]],
            }

    monkeypatch.setattr(service, "_get_collection", lambda: DummyCollection())
    results = service.similarity_search([0.1, 0.2], limit=1)
    assert results[0].filename == "file.txt"
    assert results[0].score == 0.8
