from __future__ import annotations

from app.api.dependencies import get_current_user, get_rag_service
from app.models.user import User
from app.schemas.document import SearchResult


class FakeRagService:
    def search_with_fallback(self, session, query, limit=5):
        return [SearchResult(filename="policy.pdf", page=2, text="leave policy", score=0.95, document_id=9)]


def test_search_endpoint_returns_ranked_chunks(client, auth_headers):
    user = User(id=1, username="alice", email="alice@example.com", password_hash="hash")
    client.app.dependency_overrides[get_current_user] = lambda: user
    client.app.dependency_overrides[get_rag_service] = lambda: FakeRagService()

    response = client.post("/api/search", headers=auth_headers, json={"query": "leave policy"})

    assert response.status_code == 200
    assert response.json()[0]["filename"] == "policy.pdf"
    assert response.json()[0]["score"] == 0.95

    client.app.dependency_overrides.clear()
