"""Reranker implementations behind the Reranker protocol."""

import re

from rag_platform.core.exceptions import ProviderError
from rag_platform.core.types import RetrievedChunk


class NoOpReranker:
    """Pass-through reranker used when reranking is disabled."""

    def rerank(self, query: str, chunks: list[RetrievedChunk], top_k: int) -> list[RetrievedChunk]:
        return chunks[:top_k]


class LexicalOverlapReranker:
    """Lightweight offline reranker boosting chunks with high query-term coverage.

    Useful for deterministic local evaluation without downloading cross-encoder weights.
    """

    def rerank(self, query: str, chunks: list[RetrievedChunk], top_k: int) -> list[RetrievedChunk]:
        query_terms = set(re.findall(r"[a-z0-9]+", query.lower()))
        if not query_terms or not chunks:
            return chunks[:top_k]

        scored: list[RetrievedChunk] = []
        for chunk in chunks:
            chunk_terms = set(re.findall(r"[a-z0-9]+", chunk.text.lower()))
            overlap = len(query_terms & chunk_terms) / len(query_terms)
            combined = 0.6 * overlap + 0.4 * chunk.score
            scored.append(
                RetrievedChunk(
                    chunk_id=chunk.chunk_id,
                    document_id=chunk.document_id,
                    filename=chunk.filename,
                    page_number=chunk.page_number,
                    text=chunk.text,
                    score=combined,
                    retrieval_source="reranked",
                    metadata=chunk.metadata,
                )
            )
        scored.sort(key=lambda c: c.score, reverse=True)
        return scored[:top_k]


class CrossEncoderReranker:
    """Sentence-Transformers CrossEncoder reranker (enabled via ENABLE_RERANKER=true)."""

    def __init__(self, model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2") -> None:
        try:
            from sentence_transformers import CrossEncoder
        except ImportError as exc:
            raise ProviderError(
                "sentence-transformers is required for CrossEncoderReranker. "
                "Install with: pip install -e '.[local-models]'"
            ) from exc
        self._model = CrossEncoder(model_name)

    def rerank(self, query: str, chunks: list[RetrievedChunk], top_k: int) -> list[RetrievedChunk]:
        if not chunks:
            return []
        pairs = [(query, chunk.text) for chunk in chunks]
        scores = self._model.predict(pairs)
        reranked = [
            RetrievedChunk(
                chunk_id=chunk.chunk_id,
                document_id=chunk.document_id,
                filename=chunk.filename,
                page_number=chunk.page_number,
                text=chunk.text,
                score=float(score),
                retrieval_source="reranked",
                metadata=chunk.metadata,
            )
            for chunk, score in zip(chunks, scores, strict=True)
        ]
        reranked.sort(key=lambda c: c.score, reverse=True)
        return reranked[:top_k]
