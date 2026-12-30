"""Unit tests for retrieval & evaluation metrics."""

from eval.dataset import ExpectedEvidence
from eval.metrics import mrr, ndcg_at_k, percentile, precision_at_k, recall_at_k

from rag_platform.core.types import RetrievedChunk


def _chunk(filename: str, page: int, idx: int) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=f"c{idx}",
        document_id="d1",
        filename=filename,
        page_number=page,
        text="sample",
        score=1.0,
        retrieval_source="hybrid",
    )


def test_retrieval_metrics_ranking_order() -> None:
    expected = [ExpectedEvidence(filename="a.pdf", page=2)]
    retrieved = [_chunk("b.pdf", 1, 0), _chunk("a.pdf", 2, 1), _chunk("c.pdf", 1, 2)]

    assert recall_at_k(retrieved, expected, k=3) == 1.0
    assert recall_at_k(retrieved, expected, k=1) == 0.0
    assert precision_at_k(retrieved, expected, k=2) == 0.5
    assert mrr(retrieved, expected) == 0.5
    assert 0.6 < ndcg_at_k(retrieved, expected, k=3) < 0.7


def test_percentile_calculation() -> None:
    assert percentile([10.0, 20.0, 30.0, 40.0, 50.0], 50) == 30.0
    assert percentile([10.0, 20.0, 30.0, 40.0, 50.0], 95) == 48.0
