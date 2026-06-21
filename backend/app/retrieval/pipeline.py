from __future__ import annotations

import re
from typing import TYPE_CHECKING
from app.schemas.document import SearchResult
from app.services.chunk_utils import is_boilerplate_chunk

if TYPE_CHECKING:
    from app.services.embedding_service import EmbeddingService
    from app.services.vector_service import VectorService, VectorRecord
    from sqlalchemy.orm import Session


def is_standalone_heading(text: str) -> bool:
    """Return True if the text is only headings/metadata with no body text."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        return True
    
    heading_pattern = re.compile(
        r"^(?:"
        r"#+\s+.*|"  # Markdown heading
        r"(?:chapter|unit|section|part|appendix)\s+\d+.*|"  # Section markers
        r"[A-Z0-9\s\-\.\,\(\)]+"  # All caps line
        r")$",
        flags=re.IGNORECASE
    )
    
    for line in lines:
        if len(line) > 80:
            return False
        # If it contains standard punctuation/lowercase characters, it is body text
        if any(c.islower() for c in line):
            # Check if it matches markdown heading or chapter pattern
            if not (line.startswith("#") or re.match(r"^(?:chapter|unit|section|part|appendix)\s+\d+", line, re.IGNORECASE)):
                return False
        elif not heading_pattern.match(line):
            return False
            
    return True


def is_repeated_header_footer(text: str) -> bool:
    """Return True if the entire chunk matches repeated header/footer boilerplate."""
    cleaned = text.strip()
    if not cleaned:
        return True
        
    # Check for page numbers, copyright, confidentiality warnings
    patterns = [
        r"^page\s+\d+\s*(?:of\s*\d+)?$",
        r"^\d+\s*of\s*\d+$",
        r"^confidential.*$",
        r"^all\s+rights\s+reserved.*$",
        r"^draft\s+version.*$",
        r"^copyright\s+.*$"
    ]
    for pattern in patterns:
        if re.match(pattern, cleaned, re.IGNORECASE):
            return True
            
    return False


class RetrievalPipeline:
    """Consolidated RAG retrieval pipeline doing Stage 1 filters and Stage 2 reranking."""

    def __init__(self, embedding_service: EmbeddingService, vector_service: VectorService, min_chunk_tokens: int | None = None) -> None:
        self.embedding_service = embedding_service
        self.vector_service = vector_service
        self._min_chunk_tokens = min_chunk_tokens

    def run(self, query: str, session: Session | None = None, limit: int = 3, initial_candidates_limit: int = 16) -> list[SearchResult]:
        min_tokens = self._min_chunk_tokens
        if min_tokens is None:
            from app.config.settings import get_settings
            min_tokens = get_settings().min_chunk_tokens

        # Stage 1: Retrieval
        query_embedding = self.embedding_service.embed_query(query)
        
        # Get candidates from vector search
        vector_records = self.vector_service.similarity_search(query_embedding, limit=initial_candidates_limit)
        
        # Get candidates from database keyword search if session is available
        keyword_records = []
        if session is not None:
            keyword_records = self._keyword_search_chunks(session, query, limit=initial_candidates_limit)
            
        # Merge vector and keyword candidates
        merged_records = self._merge_records(keyword_records, vector_records)
        
        # Sort by initial score/distance
        sorted_records = sorted(merged_records, key=lambda r: r.score or 0.0, reverse=True)
        
        # Apply Stage 1 Filtering
        filtered_records = []
        for record in sorted_records:
            # 1. Filter out chunks with length < min_tokens
            tokens = record.text.split()
            if len(tokens) < min_tokens:
                continue
                
            # 2. Filter out table of contents chunks
            if is_boilerplate_chunk(record.text):
                continue
                
            # 3. Filter out standalone heading chunks
            if is_standalone_heading(record.text):
                continue
                
            # 4. Filter out repeated headers/footers
            if is_repeated_header_footer(record.text):
                continue
                
            filtered_records.append(record)

        if not filtered_records:
            return []

        # 5. Remove duplicates (cosine similarity threshold > 0.95)
        # Compute embeddings for all filtered chunks
        chunk_texts = [r.text for r in filtered_records]
        if hasattr(self.embedding_service, "embed_documents"):
            chunk_embeddings = self.embedding_service.embed_documents(chunk_texts)
        elif hasattr(self.embedding_service, "embed_texts"):
            chunk_embeddings = self.embedding_service.embed_texts(chunk_texts)
        else:
            chunk_embeddings = [self.embedding_service.embed_query(text) for text in chunk_texts]
        
        unique_records = []
        unique_embeddings = []
        
        for record, embedding in zip(filtered_records, chunk_embeddings):
            is_duplicate = False
            for existing_emb in unique_embeddings:
                sim = self._cosine_similarity(embedding, existing_emb)
                if sim > 0.95:
                    is_duplicate = True
                    break
            if not is_duplicate:
                unique_records.append(record)
                unique_embeddings.append(embedding)

        # Keep top 8 candidates after filtering
        candidates = unique_records[:8]
        candidate_embeddings = unique_embeddings[:8]
        
        if not candidates:
            return []

        # Stage 2: Reranking
        # Rank the candidates using relevance score (cosine similarity to the query embedding)
        scored_candidates = []
        for record, embedding in zip(candidates, candidate_embeddings):
            rel_score = self._cosine_similarity(query_embedding, embedding)
            scored_candidates.append(
                SearchResult(
                    filename=record.filename,
                    page=record.page_number,
                    text=record.text,
                    score=rel_score,
                    document_id=record.document_id
                )
            )
            
        # Sort candidates by relevance score
        ranked_candidates = sorted(scored_candidates, key=lambda x: x.score, reverse=True)
        
        # Select top 3 (or limit)
        return ranked_candidates[:limit]

    @staticmethod
    def _cosine_similarity(a: list[float], b: list[float]) -> float:
        dot = sum(x * y for x, y in zip(a, b))
        norm_a = sum(x * x for x in a) ** 0.5
        norm_b = sum(x * x for x in b) ** 0.5
        if norm_a == 0.0 or norm_b == 0.0:
            return 0.0
        return dot / (norm_a * norm_b)

    @staticmethod
    def _merge_records(keyword_group: list[VectorRecord], vector_group: list[VectorRecord]) -> list[VectorRecord]:
        merged: dict[str, VectorRecord] = {}
        for record in keyword_group + vector_group:
            existing = merged.get(record.id)
            if existing is None or (record.score or 0.0) > (existing.score or 0.0):
                merged[record.id] = record
        return list(merged.values())

    def _keyword_search_chunks(self, session: Session, query: str, limit: int) -> list[VectorRecord]:
        from app.models.document import Document, DocumentChunk
        from app.services.vector_service import VectorRecord
        
        terms = self._query_terms(query)
        if not terms:
            return []

        rows = (
            session.query(DocumentChunk, Document)
            .join(Document, Document.id == DocumentChunk.document_id)
            .all()
        )
        scored: list[tuple[float, VectorRecord]] = []
        for chunk, document in rows:
            searchable = f"{document.filename} {chunk.text}".lower()
            matched_terms = sum(1 for term in terms if term in searchable)
            if matched_terms == 0:
                continue
            occurrences = sum(searchable.count(term) for term in terms)
            score = min(0.99, 0.45 + (matched_terms / len(terms)) * 0.4 + min(occurrences, 8) * 0.02)
            scored.append(
                (
                    score,
                    VectorRecord(
                        id=chunk.vector_id,
                        document_id=document.id,
                        filename=document.filename,
                        page_number=chunk.page_number,
                        text=chunk.text,
                        score=score,
                    ),
                )
            )

        scored.sort(key=lambda item: item[0], reverse=True)
        return [record for _, record in scored[:limit]]

    @staticmethod
    def _query_terms(query: str) -> list[str]:
        stopwords = {
            "a", "an", "and", "are", "about", "for", "in", "is", "it", "of", "on", "or",
            "tell", "the", "then", "to", "what", "you",
        }
        terms = re.findall(r"[a-zA-Z0-9][a-zA-Z0-9+#.-]*", query.lower())
        return [term for term in terms if len(term) > 1 and term not in stopwords]
