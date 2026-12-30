"""Lightweight domain dataclasses shared across pipeline stages.

Keeping these plain dataclasses decoupled from SQLAlchemy ORM models lets
each stage (loader, chunker, retriever, generator) be tested in pure Python.
"""

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class PageContent:
    """Text extracted from a single page (or section) of a source document."""

    page_number: int
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class LoadedDocument:
    """Result of parsing a raw file into structured page-level text."""

    filename: str
    mime_type: str
    page_count: int
    pages: list[PageContent]
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ChunkData:
    """A single text chunk ready for embedding and storage."""

    chunk_id: str
    document_id: str
    chunk_index: int
    page_number: int
    text: str
    token_estimate: int
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RetrievedChunk:
    """A chunk returned by the retrieval layer with its relevance score."""

    chunk_id: str
    document_id: str
    filename: str
    page_number: int
    text: str
    score: float
    retrieval_source: str  # "dense", "keyword", "hybrid", or "reranked"
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Citation:
    """A verified reference linking part of an answer back to a retrieved chunk."""

    chunk_id: str
    document_id: str
    page: int


@dataclass(frozen=True)
class LLMResponse:
    """Raw structured response returned by an LLMProvider."""

    raw_text: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    estimated_cost_usd: float


@dataclass(frozen=True)
class GenerationResult:
    """Final validated answer returned by the GenerationService."""

    answer: str
    citations: list[Citation]
    abstained: bool
    reason: str | None
    dropped_citation_ids: list[str]
    model: str
    prompt_tokens: int
    completion_tokens: int
    estimated_cost_usd: float
