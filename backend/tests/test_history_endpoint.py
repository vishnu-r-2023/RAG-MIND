from __future__ import annotations

from app.api.dependencies import get_current_user
from app.models.chat import Chat
from app.models.user import User


def test_history_list_and_delete(client, auth_headers, db_session):
    user = db_session.query(User).filter_by(username="alice").one()

    chat = Chat(user_id=user.id, question="Q", answer="A")
    db_session.add(chat)
    db_session.commit()
    db_session.refresh(chat)

    client.app.dependency_overrides[get_current_user] = lambda: user

    history = client.get("/api/history", headers=auth_headers)
    assert history.status_code == 200
    assert history.json()[0]["question"] == "Q"

    deleted = client.delete(f"/api/history/{chat.id}", headers=auth_headers)
    assert deleted.status_code == 204

    client.app.dependency_overrides.clear()


def test_history_sessions_can_be_renamed_and_deleted(client, auth_headers, db_session):
    user = db_session.query(User).filter_by(username="alice").one()
    chat = Chat(user_id=user.id, session_id="session-a", question="What is onboarding?", answer="Use the handbook.")
    db_session.add(chat)
    db_session.commit()

    client.app.dependency_overrides[get_current_user] = lambda: user

    sessions = client.get("/api/history/sessions", headers=auth_headers)
    assert sessions.status_code == 200
    assert sessions.json()[0]["session_id"] == "session-a"

    renamed = client.patch("/api/history/sessions/session-a", headers=auth_headers, json={"title": "Onboarding"})
    assert renamed.status_code == 200
    assert renamed.json()["title"] == "Onboarding"

    deleted = client.delete("/api/history/sessions/session-a", headers=auth_headers)
    assert deleted.status_code == 204
    assert db_session.query(Chat).filter_by(session_id="session-a").first() is None

    client.app.dependency_overrides.clear()
