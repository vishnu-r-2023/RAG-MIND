from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, get_vector_service
from app.database.session import get_db
from app.models.document import Document, DocumentChunk
from app.models.user import User
from app.schemas.document import DocumentMetadata, DocumentRead
from app.services.vector_service import VectorService

router = APIRouter(prefix="/documents", tags=["documents"])


def _file_size(path: str) -> int | None:
    try:
        return Path(path).stat().st_size
    except OSError:
        return None


def _document_payload(document: Document, pages: int | None, chunk_count: int) -> DocumentRead:
    return DocumentRead(
        id=document.id,
        filename=document.filename,
        mime_type=document.mime_type,
        status=document.status,
        created_at=document.created_at,
        pages=pages,
        size=_file_size(document.stored_path),
        chunk_count=chunk_count,
    )


@router.get("", response_model=list[DocumentRead])
def list_documents(
    search: str | None = Query(default=None, max_length=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[DocumentRead]:
    """List uploaded documents with derived metadata."""

    _ = current_user
    query = db.query(Document)
    if search:
        query = query.filter(Document.filename.ilike(f"%{search}%"))

    documents = query.order_by(Document.created_at.desc()).all()
    if not documents:
        return []

    document_ids = [document.id for document in documents]
    stats = (
        db.query(
            DocumentChunk.document_id,
            func.count(DocumentChunk.id).label("chunk_count"),
            func.max(DocumentChunk.page_number).label("pages"),
        )
        .filter(DocumentChunk.document_id.in_(document_ids))
        .group_by(DocumentChunk.document_id)
        .all()
    )
    stats_by_id = {row.document_id: row for row in stats}

    return [
        _document_payload(
            document,
            pages=stats_by_id.get(document.id).pages if document.id in stats_by_id else None,
            chunk_count=stats_by_id.get(document.id).chunk_count if document.id in stats_by_id else 0,
        )
        for document in documents
    ]


@router.get("/{document_id}", response_model=DocumentMetadata)
def get_document_metadata(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DocumentMetadata:
    """Return document metadata and representative snippets."""

    _ = current_user
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    chunks = (
        db.query(DocumentChunk)
        .filter(DocumentChunk.document_id == document_id)
        .order_by(DocumentChunk.chunk_index.asc())
        .limit(5)
        .all()
    )
    chunk_count, pages = (
        db.query(func.count(DocumentChunk.id), func.max(DocumentChunk.page_number))
        .filter(DocumentChunk.document_id == document_id)
        .one()
    )

    payload = _document_payload(document, pages=pages, chunk_count=chunk_count)
    return DocumentMetadata(**payload.model_dump(), stored_path=document.stored_path, snippets=[chunk.text for chunk in chunks])


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    vector_service: VectorService = Depends(get_vector_service),
) -> None:
    """Delete a document and its indexed chunks."""

    _ = current_user
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    vector_service.delete_document(document_id)
    db.delete(document)
    db.commit()
