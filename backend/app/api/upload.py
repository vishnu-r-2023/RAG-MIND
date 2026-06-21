from __future__ import annotations

import logging
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, get_rag_service
from app.database.session import get_db
from app.models.document import Document, DocumentChunk
from app.models.user import User
from app.schemas.document import UploadResponse
from app.services.chunk_service import ChunkService
from app.services.document_service import DocumentService
from app.services.embedding_service import EmbeddingService
from app.services.vector_service import VectorRecord, VectorService

router = APIRouter(tags=["upload"])
logger = logging.getLogger(__name__)


@router.post("/upload", response_model=UploadResponse, status_code=status.HTTP_201_CREATED)
def upload_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    document_service: DocumentService = Depends(DocumentService),
    chunk_service: ChunkService = Depends(ChunkService),
    embedding_service: EmbeddingService = Depends(EmbeddingService),
    vector_service: VectorService = Depends(VectorService),
) -> UploadResponse:
    """Upload a document, extract text, chunk it, embed it, and store vectors."""

    filename = file.filename or "upload.bin"
    mime_type = file.content_type or "application/octet-stream"
    raw = file.file.read()
    file_size = len(raw)
    suffix = Path(filename).suffix.lower()
    parser_used = {"pdf": "PyMuPDF/fitz", "docx": "python-docx", "txt": "built-in"}.get(suffix.lstrip("."), "unknown")

    logger.info(
        "upload_start",
        extra={
            "file_name": filename,
            "mime_type": mime_type,
            "file_size": file_size,
            "parser_used": parser_used,
        },
    )

    if not raw:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Empty file")

    try:
        saved_path = document_service.save_upload(filename, raw)
    except ValueError as exc:
        detail = str(exc)
        code = status.HTTP_413_REQUEST_ENTITY_TOO_LARGE if detail == "File too large" else status.HTTP_400_BAD_REQUEST
        logger.warning("upload_validation_failed", extra={"file_name": filename, "detail": detail})
        raise HTTPException(status_code=code, detail=detail) from exc

    logger.info("upload_saved", extra={"file_name": filename, "upload_path": str(saved_path)})

    try:
        extracted = document_service.extract_text(saved_path)
    except Exception as exc:
        # Log the FULL stack trace so the real root cause is visible
        logger.exception(
            "upload_extract_failed",
            extra={
                "file_name": filename,
                "mime_type": mime_type,
                "file_size": file_size,
                "upload_path": str(saved_path),
                "parser_used": parser_used,
                "parser_exception": repr(exc),
            },
        )
        # Also print to stdout so it shows up in the terminal
        import traceback
        print(f"\n{'='*60}")
        print(f"UPLOAD EXTRACT FAILURE for {filename!r}")
        print(f"  mime_type   : {mime_type}")
        print(f"  file_size   : {file_size}")
        print(f"  upload_path : {saved_path}")
        print(f"  parser_used : {parser_used}")
        print(f"  exception   : {exc!r}")
        print(f"{'='*60}")
        traceback.print_exc()
        print(f"{'='*60}\n")

        # Return the REAL error message during development
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Text extraction failed ({parser_used}): {exc}",
        ) from exc

    document = Document(filename=filename, stored_path=str(saved_path), mime_type=mime_type, status="processed")
    db.add(document)
    db.commit()
    db.refresh(document)

    stored_chunks: list[DocumentChunk] = []
    vector_records: list[VectorRecord] = []
    chunk_texts: list[str] = []

    for page_index, page_text in enumerate(extracted.pages or [extracted.text], start=1):
        for chunk in chunk_service.chunk_text(page_text, document_id=document.id, filename=document.filename, page_number=page_index):
            vector_id = chunk.chunk_id
            chunk_row = DocumentChunk(
                document_id=document.id,
                chunk_index=chunk.chunk_index,
                page_number=chunk.page_number,
                text=chunk.text,
                vector_id=vector_id,
            )
            stored_chunks.append(chunk_row)
            vector_records.append(
                VectorRecord(
                    id=vector_id,
                    document_id=document.id,
                    filename=document.filename,
                    page_number=chunk.page_number,
                    text=chunk.text,
                )
            )
            chunk_texts.append(chunk.text)

    db.add_all(stored_chunks)
    db.commit()

    embeddings = embedding_service.embed_documents(chunk_texts) if chunk_texts else []
    if vector_records and embeddings:
        vector_service.add_documents(vector_records, embeddings)

    logger.info("upload_document_complete", extra={"user_id": current_user.id, "document_id": document.id, "document_name": document.filename})
    return UploadResponse(document_id=document.id, filename=document.filename, status=document.status)
