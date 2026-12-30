"""Programmatic citation validation to prevent fabricated or mismatched references."""

from rag_platform.core.types import Citation, RetrievedChunk


def validate_citations(
    raw_citations: list[dict],
    allowed_chunks: list[RetrievedChunk],
) -> tuple[list[Citation], list[str]]:
    """Filter model-proposed citations against the actual retrieved passages.

    Returns (verified_citations, dropped_chunk_ids). Any citation whose chunk_id
    was not retrieved is dropped and recorded so callers can audit hallucinations.
    """
    chunk_lookup = {chunk.chunk_id: chunk for chunk in allowed_chunks}
    verified: list[Citation] = []
    dropped: list[str] = []
    seen: set[str] = set()

    for item in raw_citations:
        if not isinstance(item, dict):
            continue
        cid = str(item.get("chunk_id", "")).strip()
        if not cid or cid not in chunk_lookup:
            dropped.append(cid or "<missing>")
            continue
        if cid in seen:
            continue
        seen.add(cid)
        chunk = chunk_lookup[cid]
        # Authoritatively source document_id and page from the verified chunk record
        verified.append(
            Citation(
                chunk_id=chunk.chunk_id,
                document_id=chunk.document_id,
                page=chunk.page_number,
            )
        )

    return verified, dropped
