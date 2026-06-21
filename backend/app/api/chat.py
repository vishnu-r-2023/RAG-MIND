from __future__ import annotations

import json
import logging
from typing import AsyncIterator

from fastapi import APIRouter, Depends, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, get_rag_service
from app.database.session import get_db
from app.models.user import User
from app.schemas.document import ChatRequest, ChatResponse, TitleRequest, TitleResponse
from app.services.llm_service import build_fallback_answer
from app.services.rag_service import RagService

router = APIRouter(tags=["chat"])
logger = logging.getLogger(__name__)


@router.post("/chat", response_model=ChatResponse, status_code=status.HTTP_200_OK)
async def chat(
    payload: ChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    rag_service: RagService = Depends(get_rag_service),
) -> ChatResponse:
    """Answer a chat question using retrieved document context."""

    session_id = payload.session_id or rag_service.new_session_id()
    return await rag_service.chat(db, current_user.id, payload.question, session_id=session_id)


@router.post("/chat/stream")
async def chat_stream(
    payload: ChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    rag_service: RagService = Depends(get_rag_service),
) -> StreamingResponse:
    """Stream a chat answer as Server-Sent Events."""

    _ = current_user

    async def event_stream() -> AsyncIterator[str]:
        session_id = payload.session_id or rag_service.new_session_id()
        direct_response = getattr(rag_service, "direct_response", lambda question: None)(payload.question)
        if direct_response is not None:
            for token in direct_response.split():
                chunk = f"{token} "
                yield f"data: {json.dumps({'token': chunk, 'session_id': session_id})}\n\n"

            from app.models.chat import Chat

            db.add(Chat(user_id=current_user.id, session_id=session_id, question=payload.question, answer=direct_response))
            db.commit()
            yield "event: done\ndata: {}\n\n"
            return

        prompt, system_prompt, user_prompt, sources, resolved_session_id, _ = await rag_service.stream_chat(
            db,
            current_user.id,
            payload.question,
            session_id=session_id,
        )
        answer_parts: list[str] = []
        try:
            async for token in rag_service.llm_service.stream_generate(
                prompt,
                system_prompt=system_prompt,
                user_prompt=user_prompt,
            ):
                answer_parts.append(token)
                yield f"data: {json.dumps({'token': token, 'session_id': session_id})}\n\n"
        except Exception:
            if "".join(answer_parts).strip():
                raise
            logger.exception("chat_stream_llm_failed_before_output")

        if not "".join(answer_parts).strip():
            fallback_answer = build_fallback_answer(prompt)
            answer_parts = []
            for token in fallback_answer.split():
                chunk = f"{token} "
                answer_parts.append(chunk)
                yield f"data: {json.dumps({'token': chunk, 'session_id': session_id})}\n\n"

        yield f"data: {json.dumps({'sources': [source.model_dump() for source in sources], 'session_id': resolved_session_id})}\n\n"
        from app.models.chat import Chat

        db.add(Chat(user_id=current_user.id, session_id=resolved_session_id, question=payload.question, answer="".join(answer_parts).strip()))
        db.commit()
        yield "event: done\ndata: {}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.post("/chat/title", response_model=TitleResponse, status_code=status.HTTP_200_OK)
async def generate_chat_title(
    payload: TitleRequest,
    current_user: User = Depends(get_current_user),
    rag_service: RagService = Depends(get_rag_service),
) -> TitleResponse:
    """Generate a concise title for a chat session based on the first question using LLM."""

    _ = current_user
    question = payload.question.strip()
    if not question:
        return TitleResponse(title="New Chat")

    prompt = (
        "You are a helpful assistant that generates extremely short, concise titles for chat conversations.\n"
        "Analyze the following user's first query and generate a title of 2 to 5 words summarizing the topic.\n"
        "Do NOT use quotes, markdown formatting, punctuation, or labels/prefixes like 'Title:'.\n"
        "Return ONLY the plain title text.\n\n"
        f"User message: {question}\n\n"
        "Concise title:"
    )
    try:
        title = await rag_service.llm_service.generate(prompt, max_tokens=15, temperature=0.3)
        title = title.strip().strip('"\'').strip()
        if not title or len(title) < 2:
            title = question[:40] + "..." if len(question) > 40 else question
    except Exception as e:
        logger.warning(f"Failed to generate LLM chat title: {e}")
        title = question[:40] + "..." if len(question) > 40 else question

    return TitleResponse(title=title)
