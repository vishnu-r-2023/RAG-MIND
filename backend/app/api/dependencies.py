from __future__ import annotations

from functools import lru_cache

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.auth.security import decode_access_token
from app.database.session import get_db
from app.models.user import User
from app.services.embedding_service import EmbeddingService, get_embedding_service
from app.services.llm_service import BaseLLMProvider, LLMService
from app.services.rag_service import RagService
from app.services.vector_service import VectorService

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Resolve the authenticated user from a JWT."""

    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing token")
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = int(payload["sub"])
    except Exception as exc:  # pragma: no cover - auth boundary
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token") from exc

    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return user


@lru_cache(maxsize=1)
def get_vector_service() -> VectorService:
    """Return a vector service instance."""

    return VectorService()


@lru_cache(maxsize=1)
def get_llm_service() -> LLMService:
    """Return an LLM service instance."""

    return LLMService()


def get_rag_service(
    embedding_service: EmbeddingService = Depends(get_embedding_service),
    vector_service: VectorService = Depends(get_vector_service),
    llm_service: BaseLLMProvider = Depends(get_llm_service),
) -> RagService:
    """Build a RAG service with injected dependencies."""

    return RagService(embedding_service=embedding_service, vector_service=vector_service, llm_service=llm_service)
