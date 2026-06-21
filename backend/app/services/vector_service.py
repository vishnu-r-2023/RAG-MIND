from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.config.settings import get_settings


@dataclass(slots=True)
class VectorRecord:
    """Vector database record payload."""

    id: str
    document_id: int
    filename: str
    page_number: int | None
    text: str
    score: float | None = None


class VectorService:
    """ChromaDB backed vector store wrapper."""

    def __init__(self, persist_dir: str | None = None, collection_name: str = "documents") -> None:
        self.persist_dir = Path(persist_dir or get_settings().chroma_persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.collection_name = collection_name
        self._client = None
        self._collection = None

    def _get_collection(self):
        if self._collection is None:
            try:
                import chromadb

                self._client = chromadb.PersistentClient(path=str(self.persist_dir))
                self._collection = self._client.get_or_create_collection(name=self.collection_name, metadata={"hnsw:space": "cosine"})
            except Exception:
                self._collection = _InMemoryCollection()
        return self._collection

    def add_documents(self, records: list[VectorRecord], embeddings: list[list[float]]) -> None:
        """Insert chunk vectors into ChromaDB."""

        if not records:
            return
        collection = self._get_collection()
        collection.add(
            ids=[record.id for record in records],
            embeddings=embeddings,
            documents=[record.text for record in records],
            metadatas=[
                {
                    "document_id": record.document_id,
                    "filename": record.filename,
                    "page": record.page_number,
                    "chunk_id": record.id,
                }
                for record in records
            ],
        )

    def add_chunks(self, records: list[VectorRecord], embeddings: list[list[float]]) -> None:
        """Compatibility alias for older callers."""

        self.add_documents(records, embeddings)

    def update_document(self, record: VectorRecord, embedding: list[float]) -> None:
        """Update or replace a chunk vector."""

        collection = self._get_collection()
        collection.upsert(
            ids=[record.id],
            embeddings=[embedding],
            documents=[record.text],
            metadatas=[
                {
                    "document_id": record.document_id,
                    "filename": record.filename,
                    "page": record.page_number,
                    "chunk_id": record.id,
                }
            ],
        )

    def update_chunk(self, record: VectorRecord, embedding: list[float]) -> None:
        """Compatibility alias for older callers."""

        self.update_document(record, embedding)

    def delete_document(self, document_id: int) -> None:
        """Delete vectors belonging to a document."""

        collection = self._get_collection()
        results = collection.get(where={"document_id": document_id})
        ids = results.get("ids", [])
        if ids:
            collection.delete(ids=ids)

    def delete_by_document_id(self, document_id: int) -> None:
        """Compatibility alias for older callers."""

        self.delete_document(document_id)

    def similarity_search(self, query_embedding: list[float], limit: int = 5) -> list[VectorRecord]:
        """Run a cosine similarity search."""

        collection = self._get_collection()
        result = collection.query(query_embeddings=[query_embedding], n_results=limit, include=["documents", "metadatas", "distances"])
        return self._normalize_query_result(result)

    @staticmethod
    def _normalize_query_result(result: dict[str, Any]) -> list[VectorRecord]:
        records: list[VectorRecord] = []
        ids = result.get("ids", [[]])[0]
        documents = result.get("documents", [[]])[0]
        metadatas = result.get("metadatas", [[]])[0]
        distances = result.get("distances", [[]])[0]
        for vector_id, document, metadata, distance in zip(ids, documents, metadatas, distances):
            records.append(
                VectorRecord(
                    id=vector_id,
                    document_id=int(metadata.get("document_id", 0)),
                    filename=str(metadata.get("filename", "")),
                    page_number=metadata.get("page", metadata.get("page_number")),
                    text=str(document),
                    score=1.0 - float(distance),
                )
            )
        return records


class _InMemoryCollection:
    def __init__(self) -> None:
        self._items: dict[str, dict[str, Any]] = {}

    def add(self, ids, embeddings, documents, metadatas):
        for vector_id, embedding, document, metadata in zip(ids, embeddings, documents, metadatas):
            self._items[vector_id] = {"embedding": embedding, "document": document, "metadata": metadata}

    def upsert(self, ids, embeddings, documents, metadatas):
        self.add(ids, embeddings, documents, metadatas)

    def delete(self, ids):
        for vector_id in ids:
            self._items.pop(vector_id, None)

    def get(self, where):
        document_id = where.get("document_id")
        ids = [vector_id for vector_id, item in self._items.items() if item["metadata"].get("document_id") == document_id]
        return {"ids": ids}

    def query(self, query_embeddings, n_results, include):
        if not self._items:
            return {"ids": [[]], "documents": [[]], "metadatas": [[]], "distances": [[]]}
        query = query_embeddings[0]
        ranked = []
        for vector_id, item in self._items.items():
            score = _cosine_similarity(query, item["embedding"])
            ranked.append((score, vector_id, item))
        ranked.sort(reverse=True, key=lambda item: item[0])
        top = ranked[:n_results]
        return {
            "ids": [[vector_id for _, vector_id, _ in top]],
            "documents": [[item["document"] for _, _, item in top]],
            "metadatas": [[item["metadata"] for _, _, item in top]],
            "distances": [[1.0 - score for score, _, _ in top]],
        }


def _cosine_similarity(left: list[float], right: list[float]) -> float:
    paired = list(zip(left, right))
    numerator = sum(a * b for a, b in paired)
    left_norm = sum(a * a for a, _ in paired) ** 0.5
    right_norm = sum(b * b for _, b in paired) ** 0.5
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return numerator / (left_norm * right_norm)
