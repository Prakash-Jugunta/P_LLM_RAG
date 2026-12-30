"""Recursive, structure-aware text chunker with overlap and deterministic IDs.

Upgrades the original fixed word-window Chunker so splits prefer paragraph
breaks, then line breaks, then sentences, and finally words — keeping ideas
intact while preserving page numbers for accurate citations.
"""

import re

from rag_platform.chunking.cleaner import clean_text
from rag_platform.core.types import ChunkData, LoadedDocument


class RecursiveChunker:
    """Splits a LoadedDocument into overlapping chunks with stable IDs."""

    def __init__(self, chunk_size: int = 400, chunk_overlap: int = 60) -> None:
        if chunk_size <= 0:
            raise ValueError("chunk_size must be positive.")
        if chunk_overlap < 0 or chunk_overlap >= chunk_size:
            raise ValueError("chunk_overlap must be >= 0 and strictly less than chunk_size.")
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def chunk_document(self, document_id: str, loaded: LoadedDocument) -> list[ChunkData]:
        """Split every page of a LoadedDocument into ChunkData objects."""
        chunks: list[ChunkData] = []
        chunk_index = 0

        for page in loaded.pages:
            cleaned = clean_text(page.text)
            if not cleaned:
                continue

            for piece in self.split_text(cleaned):
                # Deterministic ID format makes citations human-readable and re-index safe.
                chunk_id = f"{document_id[:8]}_p{page.page_number}_c{chunk_index}"
                chunks.append(
                    ChunkData(
                        chunk_id=chunk_id,
                        document_id=document_id,
                        chunk_index=chunk_index,
                        page_number=page.page_number,
                        text=piece,
                        token_estimate=max(1, len(piece.split())),
                        metadata={
                            "filename": loaded.filename,
                            "page_number": page.page_number,
                        },
                    )
                )
                chunk_index += 1

        return chunks

    def split_text(self, text: str) -> list[str]:
        """Recursively split text by paragraphs -> lines -> sentences -> words."""
        text = clean_text(text)
        if not text:
            return []
        if len(text) <= self.chunk_size:
            return [text]

        units = self._split_into_units(text)
        return self._pack_units(units)

    def _split_into_units(self, text: str) -> list[str]:
        """Break text into semantic units small enough to pack into chunk_size."""
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
        units: list[str] = []
        for para in paragraphs:
            if len(para) <= self.chunk_size:
                units.append(para)
                continue
            # Split oversized paragraphs on sentence boundaries
            sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", para) if s.strip()]
            for sent in sentences:
                if len(sent) <= self.chunk_size:
                    units.append(sent)
                else:
                    units.extend(self._slice_long_unit(sent))
        return units

    def _slice_long_unit(self, text: str) -> list[str]:
        words = text.split()
        slices: list[str] = []
        current: list[str] = []
        current_len = 0
        for word in words:
            added = len(word) + (1 if current else 0)
            if current and current_len + added > self.chunk_size:
                slices.append(" ".join(current))
                current = [word]
                current_len = len(word)
            else:
                current.append(word)
                current_len += added
        if current:
            slices.append(" ".join(current))
        return slices

    def _pack_units(self, units: list[str]) -> list[str]:
        """Merge adjacent units up to chunk_size, carrying tail overlap into the next chunk."""
        chunks: list[str] = []
        current = ""

        for unit in units:
            candidate = f"{current}\n\n{unit}" if current else unit
            if len(candidate) <= self.chunk_size:
                current = candidate
            else:
                if current:
                    chunks.append(current)
                    overlap_tail = (
                        current[-self.chunk_overlap :].strip() if self.chunk_overlap else ""
                    )
                    current = f"{overlap_tail} {unit}".strip() if overlap_tail else unit
                    if len(current) > self.chunk_size:
                        current = unit
                else:
                    current = unit

        if current:
            chunks.append(current)
        return chunks
