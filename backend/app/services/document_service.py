from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from app.config.settings import get_settings

logger = logging.getLogger(__name__)

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}


@dataclass(slots=True)
class ExtractedDocument:
    """Extracted document content and page mapping."""

    text: str
    pages: list[str]


class DocumentService:
    """Handle upload validation, storage, and text extraction."""

    def __init__(self, upload_dir: str | None = None, max_upload_mb: int | None = None) -> None:
        settings = get_settings()
        self.upload_dir = Path(upload_dir or settings.upload_dir)
        self.max_upload_bytes = (max_upload_mb or settings.max_upload_mb) * 1024 * 1024
        self.upload_dir.mkdir(parents=True, exist_ok=True)

    def validate_filename(self, filename: str) -> None:
        """Validate file extension."""

        if Path(filename).suffix.lower() not in ALLOWED_EXTENSIONS:
            raise ValueError("Unsupported file type")

    def validate_size(self, content: bytes) -> None:
        """Validate file size."""

        if len(content) > self.max_upload_bytes:
            raise ValueError("File too large")

    def save_upload(self, filename: str, content: bytes) -> Path:
        """Persist an uploaded file to disk."""

        self.validate_filename(filename)
        self.validate_size(content)
        target = self.upload_dir / filename
        target.write_bytes(content)
        return target

    def extract_text(self, file_path: Path) -> ExtractedDocument:
        """Extract and clean text from a supported document."""

        suffix = file_path.suffix.lower()
        if suffix == ".pdf":
            return self._extract_pdf(file_path)
        if suffix == ".docx":
            return self._extract_docx(file_path)
        if suffix == ".txt":
            text = self._normalize_whitespace(file_path.read_text(encoding="utf-8", errors="ignore"))
            return ExtractedDocument(text=text, pages=[text])
        raise ValueError("Unsupported file type")

    def _extract_pdf(self, file_path: Path) -> ExtractedDocument:
        logger.info("extract_pdf_start", extra={"parser": "PyMuPDF/fitz", "file_path": str(file_path)})
        import fitz

        pages: list[str] = []
        with fitz.open(file_path) as pdf:
            for page in pdf:
                pages.append(self._normalize_whitespace(page.get_text("text")))
        text = "\n".join(page for page in pages if page.strip())
        return ExtractedDocument(text=text, pages=pages)

    def _extract_docx(self, file_path: Path) -> ExtractedDocument:
        logger.info("extract_docx_start", extra={"parser": "python-docx", "file_path": str(file_path)})
        from docx import Document as DocxDocument

        document = DocxDocument(str(file_path))
        paragraphs = [self._normalize_whitespace(paragraph.text) for paragraph in document.paragraphs if paragraph.text.strip()]
        text = "\n".join(paragraphs)
        return ExtractedDocument(text=text, pages=[text])

    @staticmethod
    def _normalize_whitespace(text: str) -> str:
        return " ".join(text.split())
