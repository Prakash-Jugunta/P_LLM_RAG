"""Document parsers for PDF (PyMuPDF), DOCX (python-docx), TXT, and Markdown."""

from io import BytesIO
from pathlib import Path

import docx
import pymupdf

from rag_platform.core.exceptions import ValidationError
from rag_platform.core.types import LoadedDocument, PageContent


class DocumentLoader:
    """Extracts page-level text and metadata from supported document formats."""

    def load_bytes(self, filename: str, data: bytes, mime_type: str) -> LoadedDocument:
        """Parse raw bytes into a LoadedDocument with page numbers preserved."""
        ext = Path(filename).suffix.lower()
        if ext == ".pdf":
            return self._load_pdf(filename, data, mime_type)
        if ext == ".docx":
            return self._load_docx(filename, data, mime_type)
        if ext in {".txt", ".md"}:
            return self._load_text(filename, data, mime_type)
        raise ValidationError(f"Unsupported file format: {ext}")

    def load_path(self, path: Path) -> LoadedDocument:
        """Convenience helper for loading a file from disk (used in CLI/eval scripts)."""
        if not path.exists():
            raise FileNotFoundError(f"File not found: {path}")
        ext = path.suffix.lower()
        mime_map = {
            ".pdf": "application/pdf",
            ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            ".txt": "text/plain",
            ".md": "text/markdown",
        }
        if ext not in mime_map:
            raise ValidationError(f"Unsupported file format: {ext}")
        return self.load_bytes(path.name, path.read_bytes(), mime_map[ext])

    def _load_pdf(self, filename: str, data: bytes, mime_type: str) -> LoadedDocument:
        try:
            pdf = pymupdf.open(stream=data, filetype="pdf")
        except Exception as exc:
            raise ValidationError(f"Failed to open PDF '{filename}': {exc}") from exc

        pages: list[PageContent] = []
        try:
            for index, page in enumerate(pdf, start=1):
                text = page.get_text("text") or ""
                if text.strip():
                    pages.append(
                        PageContent(page_number=index, text=text, metadata={"source": filename})
                    )
            pdf_meta = {k: str(v) for k, v in (pdf.metadata or {}).items() if v}
            page_count = len(pdf)
        finally:
            pdf.close()

        if not pages:
            raise ValidationError(f"No extractable text found in PDF '{filename}'.")

        return LoadedDocument(
            filename=filename,
            mime_type=mime_type,
            page_count=page_count,
            pages=pages,
            metadata=pdf_meta,
        )

    def _load_docx(self, filename: str, data: bytes, mime_type: str) -> LoadedDocument:
        try:
            document = docx.Document(BytesIO(data))
        except Exception as exc:
            raise ValidationError(f"Failed to parse DOCX '{filename}': {exc}") from exc

        paragraphs = [p.text.strip() for p in document.paragraphs if p.text and p.text.strip()]
        if not paragraphs:
            raise ValidationError(f"No extractable text found in DOCX '{filename}'.")

        combined = "\n\n".join(paragraphs)
        return LoadedDocument(
            filename=filename,
            mime_type=mime_type,
            page_count=1,
            pages=[PageContent(page_number=1, text=combined, metadata={"source": filename})],
            metadata={"paragraph_count": len(paragraphs)},
        )

    def _load_text(self, filename: str, data: bytes, mime_type: str) -> LoadedDocument:
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValidationError(f"File '{filename}' is not valid UTF-8.") from exc

        if not text.strip():
            raise ValidationError(f"Text file '{filename}' contains no non-whitespace content.")

        return LoadedDocument(
            filename=filename,
            mime_type=mime_type,
            page_count=1,
            pages=[PageContent(page_number=1, text=text, metadata={"source": filename})],
            metadata={"encoding": "utf-8"},
        )
