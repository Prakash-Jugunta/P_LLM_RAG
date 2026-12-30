"""Unit tests for file validation (magic bytes, size, encoding) and DocumentLoader."""

from io import BytesIO
from pathlib import Path

import docx
import pytest

from rag_platform.core.exceptions import ValidationError
from rag_platform.document_loader.loader import DocumentLoader
from rag_platform.document_loader.validator import compute_content_hash, validate_upload

SAMPLE_PDF = Path("sample_data/01_machine_learning_basics.pdf")


def test_validate_rejects_disguised_pdf() -> None:
    with pytest.raises(ValidationError, match="magic bytes"):
        validate_upload("fake.pdf", b"not actually a pdf", max_size_bytes=1024)


def test_validate_rejects_binary_disguised_as_txt() -> None:
    with pytest.raises(ValidationError, match="null bytes"):
        validate_upload("binary.txt", b"hello\x00world", max_size_bytes=1024)


def test_validate_rejects_oversized_file() -> None:
    with pytest.raises(ValidationError, match="maximum allowed size"):
        validate_upload("big.txt", b"a" * 2048, max_size_bytes=1024)


def test_validate_rejects_unsupported_extension() -> None:
    with pytest.raises(ValidationError, match="Unsupported file extension"):
        validate_upload("script.exe", b"MZ...", max_size_bytes=1024)


def test_loader_extracts_pdf_with_page_numbers() -> None:
    loader = DocumentLoader()
    loaded = loader.load_path(SAMPLE_PDF)
    assert loaded.page_count == 3
    assert [p.page_number for p in loaded.pages] == [1, 2, 3]
    assert "Machine learning" in loaded.pages[0].text


def test_loader_extracts_docx_bytes() -> None:
    doc = docx.Document()
    doc.add_paragraph("Retrieval-Augmented Generation grounds answers in evidence.")
    buf = BytesIO()
    doc.save(buf)
    raw = buf.getvalue()

    mime = validate_upload("notes.docx", raw, max_size_bytes=1024 * 1024)
    loaded = DocumentLoader().load_bytes("notes.docx", raw, mime)
    assert loaded.page_count == 1
    assert "grounds answers" in loaded.pages[0].text
    assert len(compute_content_hash(raw)) == 64
