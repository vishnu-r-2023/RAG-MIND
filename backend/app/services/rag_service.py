from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from uuid import uuid4

from sqlalchemy.orm import Session

from app.config.settings import get_settings
from app.models.chat import Chat
from app.schemas.document import ChatResponse, ChatSource, SearchResult
from app.services.embedding_service import EmbeddingService
from app.services.llm_service import BaseLLMProvider
from app.services.prompt_builder import PromptBuilder, PromptContext
from app.services.vector_service import VectorService
from app.retrieval.pipeline import RetrievalPipeline

logger = logging.getLogger(__name__)

GREETING_REPLY = "Hi! Ask me a question about your uploaded documents, and I'll answer with sources."
THANKS_REPLY = "You're welcome. Ask another question about your uploaded documents whenever you're ready."
HELP_REPLY = "I can answer questions about your uploaded documents, summarize sections, and cite the sources I used."
PERSONAL_REPLY = "I don't know you personally yet. I can use what you share in this chat, and I can answer questions about your uploaded documents with sources."

GREETING_TOKENS = {"hi", "hello", "hey", "hiya", "yo", "good", "morning", "afternoon", "evening", "there", "documind", "assistant"}
THANKS_TOKENS = {"thanks", "thank", "you", "thx", "ty", "documind", "assistant"}

PERSONAL_QUESTION_PATTERNS = (
    re.compile(r"\b(?:do\s+)?you\s+know\s+me\b", flags=re.I),
    re.compile(r"\bwhat\s+do\s+you\s+know\s+about\s+me\b", flags=re.I),
    re.compile(r"\bdo\s+you\s+remember\s+me\b", flags=re.I),
    re.compile(r"\bwho\s+am\s+i\b", flags=re.I),
    re.compile(r"\bwhat(?:'s|\s+is)\s+my\s+name\b", flags=re.I),
    re.compile(r"\bhave\s+we\s+met\b", flags=re.I),
)


@dataclass(slots=True)
class RetrievedChunk:
    """Chunk retrieved for RAG prompting."""

    document: str
    page: int | None
    chunk: str
    score: float


class RagService:
    """Coordinate retrieval, prompting, and chat persistence."""

    default_retrieval_limit = 8
    retrieval_candidate_multiplier = 4
    recent_history_limit = 6

    def __init__(
        self,
        embedding_service: EmbeddingService,
        vector_service: VectorService,
        llm_service: BaseLLMProvider,
        prompt_builder: PromptBuilder | None = None,
    ) -> None:
        self.embedding_service = embedding_service
        self.vector_service = vector_service
        self.llm_service = llm_service
        self.prompt_builder = prompt_builder or PromptBuilder()
        self.retrieval_pipeline = RetrievalPipeline(embedding_service, vector_service)

    def search(self, query: str, limit: int = default_retrieval_limit) -> list[SearchResult]:
        """Run semantic search over all uploaded documents."""
        return self.retrieval_pipeline.run(query, limit=limit)

    def search_with_fallback(self, session: Session, query: str, limit: int = default_retrieval_limit) -> list[SearchResult]:
        """Run vector search and supplement it with database keyword retrieval."""
        return self.retrieval_pipeline.run(query, session=session, limit=limit)

    def prepare_chat(self, session: Session, user_id: int, question: str, session_id: str | None = None, limit: int = 3) -> tuple[str, str, str, list[SearchResult], str]:
        """Build the grounded prompt and retrieve source chunks for chat."""

        resolved_session_id = session_id or "default"
        # Always retrieve top 3 chunks for context assembly
        retrieved = self.search_with_fallback(session, question, limit=3)
        self._log_retrieval_debug(question, retrieved)
        history = self._load_recent_history(session, user_id=user_id, session_id=resolved_session_id, limit=self.recent_history_limit)
        prompt_context = PromptContext(question=question, chunks=retrieved, history=history)
        system_prompt, user_prompt = self.prompt_builder.build_parts(prompt_context)
        prompt = self.prompt_builder.build(prompt_context)
        return prompt, system_prompt, user_prompt, retrieved, resolved_session_id

    @staticmethod
    def _log_retrieval_debug(question: str, retrieved: list[SearchResult]) -> None:
        if not get_settings().rag_debug:
            return

        lines = [
            "=========================",
            "RETRIEVAL DEBUG",
            "=========================",
            f"Question: {question}",
            f"Retrieved chunk count: {len(retrieved)}",
        ]
        for index, chunk in enumerate(retrieved, start=1):
            preview = chunk.text[:300].replace("\n", " ")
            lines.extend(
                [
                    "",
                    f"Chunk {index}",
                    f"File: {chunk.filename}",
                    f"Page: {chunk.page if chunk.page is not None else 'Unknown'}",
                    f"Score: {chunk.score:.2f}",
                    f"Text: {preview}",
                ]
            )
        logger.info("\n".join(lines))

    async def chat(self, session: Session, user_id: int, question: str, session_id: str | None = None, limit: int = 3) -> ChatResponse:
        """Answer a question using retrieved context and persist the exchange."""

        direct_answer = self.direct_response(question)
        if direct_answer is not None:
            resolved_session_id = session_id or "default"
            chat_row = Chat(user_id=user_id, session_id=resolved_session_id, question=question, answer=direct_answer)
            session.add(chat_row)
            session.commit()
            return ChatResponse(answer=direct_answer, sources=[], session_id=resolved_session_id)

        prompt, system_prompt, user_prompt, retrieved, resolved_session_id = self.prepare_chat(
            session,
            user_id,
            question,
            session_id=session_id,
            limit=limit,
        )
        answer = await self.llm_service.generate(prompt, system_prompt=system_prompt, user_prompt=user_prompt)
        chat_row = Chat(user_id=user_id, session_id=resolved_session_id, question=question, answer=answer)
        session.add(chat_row)
        session.commit()
        sources = [ChatSource(filename=item.filename, page=item.page, text=item.text, score=item.score) for item in retrieved]
        return ChatResponse(answer=answer, sources=sources, session_id=resolved_session_id)

    def direct_response(self, question: str) -> str | None:
        """Handle conversational turns that should not trigger document retrieval."""

        tokens = re.findall(r"[a-zA-Z]+", question.lower())
        if not tokens:
            return None

        normalized = " ".join(tokens)
        if any(pattern.search(question) for pattern in PERSONAL_QUESTION_PATTERNS):
            return PERSONAL_REPLY

        if normalized in {"help", "what can you do", "how can you help"}:
            return HELP_REPLY

        if len(tokens) <= 4 and set(tokens).issubset(GREETING_TOKENS):
            return GREETING_REPLY

        if len(tokens) <= 4 and set(tokens).issubset(THANKS_TOKENS):
            return THANKS_REPLY

        return None

    async def stream_chat(self, session: Session, user_id: int, question: str, session_id: str | None = None, limit: int = 3) -> tuple[str, str, str, list[ChatSource], str, str]:
        """Return the prompt, sources, and session id for streaming delivery."""

        prompt, system_prompt, user_prompt, retrieved, resolved_session_id = self.prepare_chat(
            session,
            user_id,
            question,
            session_id=session_id,
            limit=limit,
        )
        sources = [ChatSource(filename=item.filename, page=item.page, text=item.text, score=item.score) for item in retrieved]
        return prompt, system_prompt, user_prompt, sources, resolved_session_id, question

    def _load_recent_history(self, session: Session, *, user_id: int, session_id: str, limit: int) -> list[tuple[str, str]]:
        rows = (
            session.query(Chat)
            .filter(Chat.user_id == user_id, Chat.session_id == session_id)
            .order_by(Chat.created_at.desc())
            .limit(limit)
            .all()
        )
        rows.reverse()
        return [(row.question, row.answer) for row in rows]

    @staticmethod
    def new_session_id() -> str:
        """Create a new conversation session id."""

        return uuid4().hex
