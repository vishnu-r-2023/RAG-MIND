from __future__ import annotations

from pathlib import Path

import fitz
from docx import Document as DocxDocument

from app.services.document_service import DocumentService


def test_document_service_extracts_txt(tmp_path):
    path = tmp_path / "notes.txt"
    path.write_text("Hello   world\n\nThis is   spaced.", encoding="utf-8")
    service = DocumentService(upload_dir=str(tmp_path))
    extracted = service.extract_text(path)
    assert extracted.text == "Hello world This is spaced."
    assert extracted.pages == ["Hello world This is spaced."]


def test_document_service_extracts_docx(tmp_path):
    path = tmp_path / "notes.docx"
    doc = DocxDocument()
    doc.add_paragraph("First paragraph.")
    doc.add_paragraph("Second paragraph.")
    doc.save(path)

    service = DocumentService(upload_dir=str(tmp_path))
    extracted = service.extract_text(path)
    assert "First paragraph." in extracted.text
    assert "Second paragraph." in extracted.text


def test_document_service_extracts_pdf(tmp_path):
    path = tmp_path / "notes.pdf"
    pdf = fitz.open()
    page = pdf.new_page()
    page.insert_text((72, 72), "PDF page text")
    pdf.save(path)
    pdf.close()

    service = DocumentService(upload_dir=str(tmp_path))
    extracted = service.extract_text(path)
    assert "PDF page text" in extracted.text
    assert extracted.pages
