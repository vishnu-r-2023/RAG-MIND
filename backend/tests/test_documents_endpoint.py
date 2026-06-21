from __future__ import annotations

from app.api.dependencies import get_current_user, get_vector_service
from app.models.document import Document, DocumentChunk
from app.models.user import User


class FakeVectorService:
    def __init__(self) -> None:
        self.deleted_document_id = None

    def delete_document(self, document_id):
        self.deleted_document_id = document_id


def test_documents_list_detail_and_delete(client, auth_headers, db_session, tmp_path):
    user = db_session.query(User).filter_by(username="alice").one()
    uploaded = tmp_path / "policy.txt"
    uploaded.write_text("Leave policy requires approval.", encoding="utf-8")

    document = Document(filename="policy.txt", stored_path=str(uploaded), mime_type="text/plain", status="processed")
    db_session.add(document)
    db_session.commit()
    db_session.refresh(document)
    db_session.add(DocumentChunk(document_id=document.id, chunk_index=0, page_number=1, text="Leave policy", vector_id="chunk-1"))
    db_session.commit()

    vector_service = FakeVectorService()
    client.app.dependency_overrides[get_current_user] = lambda: user
    client.app.dependency_overrides[get_vector_service] = lambda: vector_service

    listed = client.get("/api/documents", headers=auth_headers)
    assert listed.status_code == 200
    assert listed.json()[0]["filename"] == "policy.txt"
    assert listed.json()[0]["pages"] == 1

    detail = client.get(f"/api/documents/{document.id}", headers=auth_headers)
    assert detail.status_code == 200
    assert detail.json()["snippets"] == ["Leave policy"]

    deleted = client.delete(f"/api/documents/{document.id}", headers=auth_headers)
    assert deleted.status_code == 204
    assert vector_service.deleted_document_id == document.id

    client.app.dependency_overrides.clear()
