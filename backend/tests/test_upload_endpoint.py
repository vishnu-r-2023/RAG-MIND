from __future__ import annotations

from fastapi import UploadFile

from app.api.dependencies import get_current_user
from app.models.user import User
from app.services.chunk_service import ChunkService
from app.services.document_service import DocumentService
from app.services.embedding_service import EmbeddingService
from app.services.vector_service import VectorService


class FakeEmbeddingService:
    def embed_documents(self, texts):
        return [[0.1] * 3 for _ in texts]

    def embed_texts(self, texts):
        return self.embed_documents(texts)


class FakeVectorService:
    def add_documents(self, records, embeddings):
        self.records = records
        self.embeddings = embeddings

    def add_chunks(self, records, embeddings):
        self.add_documents(records, embeddings)


def test_upload_document_endpoint(client, auth_headers, tmp_path, monkeypatch):
    user = User(id=1, username="alice", email="alice@example.com", password_hash="hash")
    client.app.dependency_overrides[get_current_user] = lambda: user
    client.app.dependency_overrides[DocumentService] = lambda: DocumentService(upload_dir=str(tmp_path))
    client.app.dependency_overrides[ChunkService] = lambda: ChunkService(chunk_size=20, chunk_overlap=5)
    client.app.dependency_overrides[EmbeddingService] = lambda: FakeEmbeddingService()
    client.app.dependency_overrides[VectorService] = lambda: FakeVectorService()

    response = client.post(
        "/api/upload",
        headers=auth_headers,
        files={"file": ("policy.txt", b"Leave policy requires manager approval.", "text/plain")},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["filename"] == "policy.txt"
    assert body["status"] == "processed"

    client.app.dependency_overrides.clear()
