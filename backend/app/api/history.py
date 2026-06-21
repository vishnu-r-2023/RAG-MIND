from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.session import get_db
from app.models.chat import Chat, ChatSession
from app.models.user import User
from app.schemas.history import ChatHistoryItem, ChatSessionSummary, ChatSessionUpdate

router = APIRouter(tags=["history"])


@router.get("/history", response_model=list[ChatHistoryItem])
def list_history(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    session_id: str | None = Query(default=None, max_length=64),
) -> list[ChatHistoryItem]:
    """List the current user's chat history."""

    query = db.query(Chat).filter(Chat.user_id == current_user.id)
    if session_id:
        query = query.filter(Chat.session_id == session_id)
    rows = query.order_by(Chat.created_at.desc()).all()
    return rows


@router.get("/history/sessions", response_model=list[ChatSessionSummary])
def list_chat_sessions(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)) -> list[ChatSessionSummary]:
    """List conversation sessions with derived titles and previews."""

    rows = (
        db.query(
            Chat.session_id,
            func.count(Chat.id).label("message_count"),
            func.max(Chat.created_at).label("updated_at"),
        )
        .filter(Chat.user_id == current_user.id)
        .group_by(Chat.session_id)
        .order_by(func.max(Chat.created_at).desc())
        .all()
    )

    titles = {
        session.session_id: session.title
        for session in db.query(ChatSession).filter(ChatSession.user_id == current_user.id).all()
    }

    summaries: list[ChatSessionSummary] = []
    for row in rows:
        latest = (
            db.query(Chat)
            .filter(Chat.user_id == current_user.id, Chat.session_id == row.session_id)
            .order_by(Chat.created_at.desc())
            .first()
        )
        title = titles.get(row.session_id) or (latest.question[:80] if latest else "New Chat")
        summaries.append(
            ChatSessionSummary(
                session_id=row.session_id,
                title=title,
                message_count=row.message_count,
                updated_at=row.updated_at,
                preview=latest.answer[:160] if latest else None,
            )
        )
    return summaries


@router.patch("/history/sessions/{session_id}", response_model=ChatSessionSummary)
def rename_chat_session(
    session_id: str,
    payload: ChatSessionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ChatSessionSummary:
    """Persist a display title for a conversation session."""

    exists = db.query(Chat).filter(Chat.user_id == current_user.id, Chat.session_id == session_id).first()
    if exists is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat session not found")

    session = db.query(ChatSession).filter(ChatSession.user_id == current_user.id, ChatSession.session_id == session_id).first()
    if session is None:
        session = ChatSession(user_id=current_user.id, session_id=session_id, title=payload.title)
        db.add(session)
    else:
        session.title = payload.title
    db.commit()

    message_count = db.query(func.count(Chat.id)).filter(Chat.user_id == current_user.id, Chat.session_id == session_id).scalar() or 0
    updated_at = db.query(func.max(Chat.created_at)).filter(Chat.user_id == current_user.id, Chat.session_id == session_id).scalar()
    return ChatSessionSummary(session_id=session_id, title=payload.title, message_count=message_count, updated_at=updated_at, preview=exists.answer[:160])


@router.delete("/history/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_chat_session(session_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)) -> None:
    """Delete all chat entries in a conversation session."""

    rows = db.query(Chat).filter(Chat.user_id == current_user.id, Chat.session_id == session_id).all()
    if not rows:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat session not found")
    for row in rows:
        db.delete(row)
    metadata = db.query(ChatSession).filter(ChatSession.user_id == current_user.id, ChatSession.session_id == session_id).first()
    if metadata:
        db.delete(metadata)
    db.commit()


@router.delete("/history/{chat_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_history(chat_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)) -> None:
    """Delete a chat history entry."""

    row = db.query(Chat).filter(Chat.id == chat_id, Chat.user_id == current_user.id).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="History item not found")
    db.delete(row)
    db.commit()
