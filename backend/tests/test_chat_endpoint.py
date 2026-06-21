from __future__ import annotations

from app.api.dependencies import get_current_user, get_rag_service
from app.models.user import User
from app.schemas.document import ChatResponse, ChatSource


class FakeRagService:
    async def chat(self, session, user_id, question, session_id=None, limit=5):
        return ChatResponse(answer="Use the HR policy.", sources=[ChatSource(filename="hr.pdf", page=1, text="HR policy", score=0.99)], session_id="session-1")

    def new_session_id(self):
        return "session-1"


def test_chat_endpoint_returns_answer(client, auth_headers):
    user = User(id=1, username="alice", email="alice@example.com", password_hash="hash")
    client.app.dependency_overrides[get_current_user] = lambda: user
    client.app.dependency_overrides[get_rag_service] = lambda: FakeRagService()

    response = client.post("/api/chat", headers=auth_headers, json={"question": "What is the policy?"})

    assert response.status_code == 200
    assert response.json()["answer"] == "Use the HR policy."
    assert response.json()["sources"][0]["filename"] == "hr.pdf"
    assert response.json()["session_id"] == "session-1"

    client.app.dependency_overrides.clear()
