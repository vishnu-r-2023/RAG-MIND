from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, get_rag_service
from app.database.session import get_db
from app.models.user import User
from app.schemas.document import SearchRequest, SearchResult
from app.services.rag_service import RagService

router = APIRouter(tags=["search"])


@router.post("/search", response_model=list[SearchResult], status_code=status.HTTP_200_OK)
def search_documents(
    payload: SearchRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    rag_service: RagService = Depends(get_rag_service),
) -> list[SearchResult]:
    """Run semantic search across all uploaded documents."""

    _ = current_user
    return rag_service.search_with_fallback(db, payload.query)
