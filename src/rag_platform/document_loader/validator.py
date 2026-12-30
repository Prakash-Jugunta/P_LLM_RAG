"""Upload validation using magic bytes, file extension, size limits, and UTF-8 checks.

Never trust a browser-supplied Content-Type header or filename extension alone;
inspecting leading magic bytes blocks disguised binaries early.
"""

import hashlib
import zipfile
from io import BytesIO
from pathlib import Path

from rag_platform.core.exceptions import ValidationError

SUPPORTED_EXTENSIONS: dict[str, str] = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
    ".md": "text/markdown",
}


def compute_content_hash(data: bytes) -> str:
    """Return a SHA-256 hex digest used for idempotent document deduplication."""
    return hashlib.sha256(data).hexdigest()


def validate_upload(filename: str, data: bytes, *, max_size_bytes: int) -> str:
    """Validate an uploaded file and return its verified MIME type."""
    if not filename or not filename.strip():
        raise ValidationError("Filename must not be empty.")

    if not data:
        raise ValidationError("Uploaded file is empty.")

    if len(data) > max_size_bytes:
        limit_mb = max_size_bytes / (1024 * 1024)
        raise ValidationError(f"File exceeds the maximum allowed size of {limit_mb:.1f} MB.")

    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        allowed = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise ValidationError(f"Unsupported file extension '{ext}'. Allowed: {allowed}")

    if ext == ".pdf":
        if not data.startswith(b"%PDF-"):
            raise ValidationError("File extension is .pdf but magic bytes do not match PDF.")
    elif ext == ".docx":
        if not data.startswith(b"PK\x03\x04"):
            raise ValidationError("File extension is .docx but magic bytes do not match DOCX.")
        try:
            with zipfile.ZipFile(BytesIO(data)) as zf:
                if "word/document.xml" not in zf.namelist():
                    raise ValidationError("Malformed DOCX archive: missing word/document.xml.")
        except zipfile.BadZipFile as exc:
            raise ValidationError("Malformed DOCX file: invalid ZIP structure.") from exc
    elif ext in {".txt", ".md"}:
        if b"\x00" in data:
            raise ValidationError("Text file contains binary null bytes.")
        try:
            data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValidationError("Text file must be valid UTF-8.") from exc

    return SUPPORTED_EXTENSIONS[ext]
