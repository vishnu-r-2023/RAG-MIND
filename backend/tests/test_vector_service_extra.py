from __future__ import annotations

from app.services.vector_service import VectorRecord, VectorService


def test_vector_service_add_update_delete_roundtrip():
    service = VectorService(persist_dir="./vector_db_test")
    record = VectorRecord(id="chunk-1", document_id=10, filename="file.txt", page_number=1, text="sample text")
    service.add_documents([record], [[0.1, 0.2, 0.3]])
    results = service.similarity_search([0.1, 0.2, 0.3], limit=1)
    assert results
    assert results[0].filename == "file.txt"
    service.update_document(record, [0.2, 0.2, 0.2])
    service.delete_document(10)
    assert service.similarity_search([0.1, 0.2, 0.3], limit=1) == []
