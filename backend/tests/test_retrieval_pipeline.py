from __future__ import annotations

import pytest
from app.schemas.document import SearchResult
from app.services.vector_service import VectorRecord
from app.retrieval.pipeline import RetrievalPipeline, is_standalone_heading, is_repeated_header_footer


class DummyEmbeddingService:
    def embed_query(self, text: str):
        return [0.1, 0.2, 0.3]

    def embed_documents(self, texts: list[str]):
        # Return mock embeddings; duplicates will have identical/close embeddings
        embeddings = []
        for text in texts:
            if "duplicate" in text.lower() or "leave policy details" in text.lower():
                embeddings.append([0.5, 0.6, 0.7])
            elif "unique" in text.lower() or "process of collecting" in text.lower():
                embeddings.append([0.1, 0.8, 0.2])
            else:
                embeddings.append([0.2, 0.3, 0.4])
        return embeddings


class DummyVectorService:
    def __init__(self, records: list[VectorRecord]) -> None:
        self.records = records

    def similarity_search(self, query_embedding, limit=5):
        return self.records


def test_is_standalone_heading():
    assert is_standalone_heading("# Overview") is True
    assert is_standalone_heading("Chapter 1: Introduction") is True
    assert is_standalone_heading("SECTION 1.1") is True
    assert is_standalone_heading("This is a standard body text sentence that should not be classed as a heading.") is False
    assert is_standalone_heading("Chapter 2\n\nThis is actually a heading followed by text so it is not standalone heading.") is False


def test_is_repeated_header_footer():
    assert is_repeated_header_footer("Page 1 of 5") is True
    assert is_repeated_header_footer("Confidential") is True
    assert is_repeated_header_footer("All Rights Reserved") is True
    assert is_repeated_header_footer("This is actual content of a document page.") is False


def test_retrieval_pipeline_filters_short_chunks():
    # Length < 40 tokens will be discarded
    short_text = "This is a short sentence chunk."
    long_text = " ".join(["word"] * 45) # 45 tokens
    
    records = [
        VectorRecord(id="1", document_id=1, filename="file1.pdf", page_number=1, text=short_text, score=0.9),
        VectorRecord(id="2", document_id=1, filename="file1.pdf", page_number=1, text=long_text, score=0.8),
    ]
    
    pipeline = RetrievalPipeline(DummyEmbeddingService(), DummyVectorService(records), min_chunk_tokens=40)
    results = pipeline.run("query", limit=5)
    
    assert len(results) == 1
    assert results[0].text == long_text


def test_retrieval_pipeline_deduplicates():
    long_text_1 = " ".join(["leave policy details"] * 15)
    long_text_2 = " ".join(["leave policy details duplicate"] * 15)
    
    records = [
        VectorRecord(id="1", document_id=1, filename="file1.pdf", page_number=1, text=long_text_1, score=0.95),
        VectorRecord(id="2", document_id=1, filename="file2.pdf", page_number=2, text=long_text_2, score=0.91),
    ]
    
    pipeline = RetrievalPipeline(DummyEmbeddingService(), DummyVectorService(records))
    results = pipeline.run("query", limit=5)
    
    assert len(results) == 1
    assert results[0].filename == "file1.pdf"
