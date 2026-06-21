from __future__ import annotations

from app.services.chunk_service import ChunkService


def test_chunk_service_splits_text():
    service = ChunkService(chunk_size=20, chunk_overlap=5)
    chunks = service.chunk_text("one two three four five six seven eight nine ten eleven twelve")
    assert chunks
    assert chunks[0].chunk_index == 0
    assert chunks[0].text
