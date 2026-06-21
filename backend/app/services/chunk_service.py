from __future__ import annotations

import re
from dataclasses import dataclass
from hashlib import sha1


@dataclass(slots=True)
class ChunkData:
    """Normalized chunk payload."""

    chunk_id: str
    document_id: int | None
    filename: str
    chunk_index: int
    text: str
    page_number: int | None


class ChunkService:
    """Split document text into overlapping chunks."""

    def __init__(self, chunk_size: int = 500, chunk_overlap: int = 100) -> None:
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def chunk_text(
        self,
        text: str,
        *,
        document_id: int | None = None,
        filename: str = "",
        page_number: int | None = None,
    ) -> list[ChunkData]:
        """Chunk text into normalized chunks."""

        chunks = self._token_aware_split(text)
        chunk_data: list[ChunkData] = []
        for index, chunk in enumerate(chunks):
            chunk_id = self._build_chunk_id(document_id=document_id, filename=filename, page_number=page_number, chunk_index=index, text=chunk)
            chunk_data.append(
                ChunkData(
                    chunk_id=chunk_id,
                    document_id=document_id,
                    filename=filename,
                    chunk_index=index,
                    text=chunk,
                    page_number=page_number,
                )
            )
        return chunk_data

    def _token_aware_split(self, text: str) -> list[str]:
        sentences = self._split_sentences(text)
        if not sentences:
            return []

        chunks: list[str] = []
        current_sentences: list[str] = []
        current_tokens = 0

        for sentence in sentences:
            sentence_tokens = self._count_tokens(sentence)
            if sentence_tokens > self.chunk_size:
                if current_sentences:
                    chunks.append(" ".join(current_sentences))
                    current_sentences, current_tokens = self._seed_overlap(chunks[-1])
                chunks.extend(self._split_long_sentence(sentence))
                current_sentences, current_tokens = [], 0
                continue

            if current_tokens + sentence_tokens > self.chunk_size and current_sentences:
                chunks.append(" ".join(current_sentences))
                current_sentences, current_tokens = self._seed_overlap(chunks[-1])

            current_sentences.append(sentence)
            current_tokens += sentence_tokens

        if current_sentences:
            chunks.append(" ".join(current_sentences))
        return chunks

    def _split_sentences(self, text: str) -> list[str]:
        normalized = " ".join(text.split())
        if not normalized:
            return []
        parts = re.split(r"(?<=[.!?])\s+", normalized)
        return [part.strip() for part in parts if part.strip()]

    def _split_long_sentence(self, sentence: str) -> list[str]:
        tokens = sentence.split()
        if not tokens:
            return []
        chunks: list[str] = []
        step = max(self.chunk_size - self.chunk_overlap, 1)
        for start in range(0, len(tokens), step):
            chunk_tokens = tokens[start : start + self.chunk_size]
            if chunk_tokens:
                chunks.append(" ".join(chunk_tokens))
        return chunks

    def _seed_overlap(self, chunk: str) -> tuple[list[str], int]:
        tokens = chunk.split()
        if not tokens or self.chunk_overlap <= 0:
            return [], 0
        overlap_tokens = tokens[-min(self.chunk_overlap, len(tokens)) :]
        return [" ".join(overlap_tokens)], len(overlap_tokens)

    @staticmethod
    def _count_tokens(text: str) -> int:
        return len(text.split())

    @staticmethod
    def _build_chunk_id(*, document_id: int | None, filename: str, page_number: int | None, chunk_index: int, text: str) -> str:
        fingerprint = sha1(f"{document_id}:{filename}:{page_number}:{chunk_index}:{text}".encode("utf-8", errors="ignore")).hexdigest()
        return f"chunk-{fingerprint[:16]}"
