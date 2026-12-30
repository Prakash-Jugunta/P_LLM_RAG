"""Unit tests for RecursiveChunker and text cleaning."""

from rag_platform.chunking.chunker import RecursiveChunker
from rag_platform.core.types import LoadedDocument, PageContent


def test_recursive_chunker_preserves_pages_and_stable_ids() -> None:
    loaded = LoadedDocument(
        filename="guide.pdf",
        mime_type="application/pdf",
        page_count=2,
        pages=[
            PageContent(
                page_number=1,
                text=(
                    "Paragraph one explains embeddings.\n\n"
                    "Paragraph two explains cosine similarity."
                ),
            ),
            PageContent(
                page_number=2,
                text="Page two discusses hybrid search and Reciprocal Rank Fusion.",
            ),
        ],
    )
    chunker = RecursiveChunker(chunk_size=60, chunk_overlap=15)
    chunks = chunker.chunk_document("doc12345-abcd", loaded)

    assert len(chunks) >= 3
    assert chunks[0].chunk_id == "doc12345_p1_c0"
    assert chunks[-1].page_number == 2
    assert all(c.metadata["filename"] == "guide.pdf" for c in chunks)


def test_chunker_rejects_invalid_overlap() -> None:
    try:
        RecursiveChunker(chunk_size=100, chunk_overlap=100)
        raise AssertionError("Expected ValueError when chunk_overlap >= chunk_size")
    except ValueError:
        pass
