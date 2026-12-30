"""Deterministic text normalization prior to chunking."""

import re


def clean_text(text: str) -> str:
    """Normalize line endings, collapse noisy whitespace, and remove control chars.

    Preserves paragraph breaks (double newlines) so the recursive chunker can
    split along natural semantic boundaries first.
    """
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # Strip non-printable control characters except newline and tab
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
    # Collapse runs of spaces/tabs on a line
    text = re.sub(r"[ \t]+", " ", text)
    # Collapse 3+ consecutive newlines down to a single paragraph break
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
