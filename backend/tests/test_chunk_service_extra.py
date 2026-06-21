from __future__ import annotations

from app.services.chunk_service import ChunkService


def test_chunk_service_long_sentence_and_metadata():
    service = ChunkService(chunk_size=5, chunk_overlap=2)
    text = "One two three four five six seven eight nine ten. Another sentence here."
    chunks = service.chunk_text(text, document_id=42, filename="notes.txt", page_number=3)

    assert chunks
    assert chunks[0].document_id == 42
    assert chunks[0].filename == "notes.txt"
    assert chunks[0].page_number == 3
    assert chunks[0].chunk_id.startswith("chunk-")
    assert any("Another sentence" in chunk.text for chunk in chunks)
