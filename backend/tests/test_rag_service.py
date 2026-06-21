from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.session import Base
from app.models.chat import Chat
from app.models.document import Document, DocumentChunk
from app.models.user import User
from app.services.rag_service import RagService


class DummyEmbeddingService:
    def embed_query(self, text: str):
        return [0.1, 0.2]


class DummyVectorService:
    def similarity_search(self, query_embedding, limit=5):
        from app.services.vector_service import VectorRecord

        return [VectorRecord(id="1", document_id=7, filename="policy.pdf", page_number=3, text="Leave policy details", score=0.91)]


class EmptyVectorService:
    def similarity_search(self, query_embedding, limit=5):
        return []


class FailingEmbeddingService:
    def embed_query(self, text: str):
        raise AssertionError("Greeting should not be embedded")


class FailingVectorService:
    def similarity_search(self, query_embedding, limit=5):
        raise AssertionError("Greeting should not run vector search")


class FailingLLMService:
    async def generate(self, prompt: str) -> str:
        raise AssertionError("Greeting should not call the LLM")


class DuplicateVectorService:
    def similarity_search(self, query_embedding, limit=5):
        from app.services.vector_service import VectorRecord

        return [
            VectorRecord(id="1", document_id=7, filename="policy.pdf", page_number=3, text="Leave policy details", score=0.95),
            VectorRecord(id="2", document_id=8, filename="policy-copy.pdf", page_number=3, text="Leave policy details", score=0.90),
        ]


class DummyLLMService:
    async def generate(self, prompt: str, **kwargs) -> str:
        return "Leave is approved after manager consent."


def test_rag_chat_persists_history(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'rag.db'}", future=True)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(bind=engine)

    session = TestingSession()
    user = User(username="tester", email="tester@example.com", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    session.add(Chat(user_id=user.id, session_id="default", question="Earlier question", answer="Earlier answer"))
    session.commit()

    service = RagService(DummyEmbeddingService(), DummyVectorService(), DummyLLMService())

    import asyncio

    result = asyncio.run(service.chat(session, user.id, "What is the leave policy?"))
    assert "Leave" in result.answer
    assert result.sources[0].filename == "policy.pdf"
    assert result.session_id == "default"


def test_rag_chat_handles_greeting_without_retrieval(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'rag.db'}", future=True)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(bind=engine)

    session = TestingSession()
    user = User(username="tester", email="tester@example.com", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    service = RagService(FailingEmbeddingService(), FailingVectorService(), FailingLLMService())

    import asyncio

    result = asyncio.run(service.chat(session, user.id, "Hi", session_id="session-hi"))

    assert "uploaded documents" in result.answer
    assert result.sources == []
    assert result.session_id == "session-hi"
    assert session.query(Chat).filter_by(session_id="session-hi").one().answer == result.answer


def test_rag_chat_handles_personal_question_without_retrieval(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'rag.db'}", future=True)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(bind=engine)

    session = TestingSession()
    user = User(username="tester", email="tester@example.com", password_hash="hash")
    session.add(user)
    session.commit()
    session.refresh(user)

    service = RagService(FailingEmbeddingService(), FailingVectorService(), FailingLLMService())

    import asyncio

    result = asyncio.run(service.chat(session, user.id, "you know me?", session_id="session-personal"))

    assert "don't know you personally" in result.answer
    assert result.sources == []
    assert result.session_id == "session-personal"


def test_rag_search_falls_back_to_database_chunks(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'rag.db'}", future=True)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(bind=engine)

    session = TestingSession()
    document = Document(filename="github-notes.pdf", stored_path="github-notes.pdf", mime_type="application/pdf", status="processed")
    session.add(document)
    session.commit()
    session.refresh(document)
    session.add(
        DocumentChunk(
            document_id=document.id,
            chunk_index=0,
            page_number=1,
            text="Git is a distributed version control system. GitHub hosts Git repositories online.",
            vector_id="chunk-git",
        )
    )
    session.commit()

    service = RagService(DummyEmbeddingService(), EmptyVectorService(), DummyLLMService())

    results = service.search_with_fallback(session, "what is git", limit=5)

    assert results
    assert results[0].filename == "github-notes.pdf"
    assert "distributed version control" in results[0].text


def test_rag_search_deduplicates_near_duplicate_chunks():
    service = RagService(DummyEmbeddingService(), DuplicateVectorService(), DummyLLMService())

    results = service.search("leave policy", limit=5)

    assert len(results) == 1
    assert results[0].filename == "policy.pdf"


class TocVectorService:
    def similarity_search(self, query_embedding, limit=5):
        from app.services.vector_service import VectorRecord

        return [
            VectorRecord(
                id="toc",
                document_id=1,
                filename="business.pdf",
                page_number=1,
                text="Unit 01: Business Analytics\nContents\nObjectives\nIntroduction\n1.1 Overview",
                score=0.95,
            ),
            VectorRecord(
                id="prose",
                document_id=1,
                filename="business.pdf",
                page_number=5,
                text="Business Analytics is the process of collecting, analyzing, and interpreting data.",
                score=0.90,
            ),
        ]


def test_rag_search_filters_table_of_contents_chunks():
    service = RagService(DummyEmbeddingService(), TocVectorService(), DummyLLMService())

    results = service.search("what is business analytics", limit=5)

    assert len(results) == 1
    assert results[0].page == 5
    assert "process of collecting" in results[0].text
