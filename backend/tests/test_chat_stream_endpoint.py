from __future__ import annotations

import json

from app.api.dependencies import get_current_user, get_rag_service
from app.models.user import User


class FakeStreamRagService:
    def new_session_id(self):
        return "session-stream"

    async def stream_chat(self, session, user_id, question, session_id=None, limit=5):
        return "Prompt", "System", "User", [], session_id or "session-stream", question

    @property
    def llm_service(self):
        class Streamer:
            async def stream_generate(self, prompt, **kwargs):
                yield "Hello "
                yield "world"

        return Streamer()


class EmptyStreamRagService(FakeStreamRagService):
    @property
    def llm_service(self):
        class Streamer:
            async def stream_generate(self, prompt, **kwargs):
                if False:
                    yield ""

        return Streamer()


class DirectResponseRagService(FakeStreamRagService):
    def direct_response(self, question):
        if question.lower() == "hi":
            return "Hi! Ask me a question about your uploaded documents, and I'll answer with sources."
        if question.lower() == "you know me?":
            return "I don't know you personally yet. I can use what you share in this chat, and I can answer questions about your uploaded documents with sources."
        return None

    async def stream_chat(self, session, user_id, question, session_id=None, limit=5):
        raise AssertionError("Direct response should not run RAG streaming")


def streamed_tokens(response_text: str) -> str:
    tokens: list[str] = []
    for chunk in response_text.split("\n\n"):
        data_line = next((line for line in chunk.splitlines() if line.startswith("data:")), None)
        if not data_line:
            continue
        data = json.loads(data_line.replace("data:", "", 1).strip())
        if data.get("token"):
            tokens.append(str(data["token"]))
    return "".join(tokens)


def test_chat_stream_endpoint_returns_sse(client, auth_headers):
    user = User(id=1, username="alice", email="alice@example.com", password_hash="hash")
    client.app.dependency_overrides[get_current_user] = lambda: user
    client.app.dependency_overrides[get_rag_service] = lambda: FakeStreamRagService()

    response = client.post("/api/chat/stream", headers=auth_headers, json={"question": "What is the policy?"})

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert "session-stream" in response.text
    assert "Hello" in response.text

    client.app.dependency_overrides.clear()


def test_chat_stream_endpoint_falls_back_when_stream_is_empty(client, auth_headers):
    user = User(id=1, username="alice", email="alice@example.com", password_hash="hash")
    client.app.dependency_overrides[get_current_user] = lambda: user
    client.app.dependency_overrides[get_rag_service] = lambda: EmptyStreamRagService()

    response = client.post("/api/chat/stream", headers=auth_headers, json={"question": "What is the policy?"})

    assert response.status_code == 200
    assert "I couldn't find that information" in streamed_tokens(response.text)
    assert "event: done" in response.text

    client.app.dependency_overrides.clear()


def test_chat_stream_endpoint_handles_greeting_without_rag(client, auth_headers):
    user = User(id=1, username="alice", email="alice@example.com", password_hash="hash")
    client.app.dependency_overrides[get_current_user] = lambda: user
    client.app.dependency_overrides[get_rag_service] = lambda: DirectResponseRagService()

    response = client.post("/api/chat/stream", headers=auth_headers, json={"question": "Hi"})

    assert response.status_code == 200
    assert "uploaded documents" in streamed_tokens(response.text)
    assert "event: done" in response.text

    client.app.dependency_overrides.clear()


def test_chat_stream_endpoint_handles_personal_question_without_rag(client, auth_headers):
    user = User(id=1, username="alice", email="alice@example.com", password_hash="hash")
    client.app.dependency_overrides[get_current_user] = lambda: user
    client.app.dependency_overrides[get_rag_service] = lambda: DirectResponseRagService()

    response = client.post("/api/chat/stream", headers=auth_headers, json={"question": "you know me?"})

    assert response.status_code == 200
    assert "don't know you personally" in streamed_tokens(response.text)
    assert "event: done" in response.text

    client.app.dependency_overrides.clear()
