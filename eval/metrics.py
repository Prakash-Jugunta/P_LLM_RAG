"""Retrieval, generation, abstention, latency, and cost metrics for RAG evaluation."""

import math
import re

from eval.dataset import ExpectedEvidence
from rag_platform.core.types import Citation, RetrievedChunk


def _is_relevant(chunk: RetrievedChunk, expected: list[ExpectedEvidence]) -> bool:
    return any(chunk.filename == ev.filename and chunk.page_number == ev.page for ev in expected)


def recall_at_k(retrieved: list[RetrievedChunk], expected: list[ExpectedEvidence], k: int) -> float:
    """Fraction of expected (filename, page) evidence pairs found in top-k retrieved chunks."""
    if not expected:
        return 1.0
    found = {(c.filename, c.page_number) for c in retrieved[:k]}
    hits = sum(1 for ev in expected if (ev.filename, ev.page) in found)
    return hits / len(expected)


def precision_at_k(
    retrieved: list[RetrievedChunk], expected: list[ExpectedEvidence], k: int
) -> float:
    """Fraction of top-k retrieved chunks that match expected evidence."""
    top = retrieved[:k]
    if not top:
        return 0.0
    hits = sum(1 for c in top if _is_relevant(c, expected))
    return hits / len(top)


def mrr(retrieved: list[RetrievedChunk], expected: list[ExpectedEvidence]) -> float:
    """Mean Reciprocal Rank: 1 / rank of the first relevant chunk (0 if none)."""
    for rank, chunk in enumerate(retrieved, start=1):
        if _is_relevant(chunk, expected):
            return 1.0 / rank
    return 0.0


def ndcg_at_k(retrieved: list[RetrievedChunk], expected: list[ExpectedEvidence], k: int) -> float:
    """Normalized Discounted Cumulative Gain at k counting each expected evidence item once."""
    if not expected:
        return 1.0
    seen_evidence: set[tuple[str, int]] = set()
    dcg = 0.0
    for rank, chunk in enumerate(retrieved[:k], start=1):
        key = (chunk.filename, chunk.page_number)
        if _is_relevant(chunk, expected) and key not in seen_evidence:
            seen_evidence.add(key)
            dcg += 1.0 / math.log2(rank + 1)

    ideal_hits = min(k, len(expected))
    idcg = sum(1.0 / math.log2(rank + 1) for rank in range(1, ideal_hits + 1))
    return (dcg / idcg) if idcg > 0 else 0.0


def citation_correctness(
    citations: list[Citation],
    retrieved: list[RetrievedChunk],
    expected: list[ExpectedEvidence],
) -> float:
    """Fraction of emitted citations that point to an expected evidence (filename, page)."""
    if not citations:
        return 0.0
    by_id = {c.chunk_id: c for c in retrieved}
    valid = 0
    for cit in citations:
        chunk = by_id.get(cit.chunk_id)
        if chunk and _is_relevant(chunk, expected):
            valid += 1
    return valid / len(citations)


def token_overlap_f1(prediction: str, reference: str) -> float:
    """Lightweight deterministic answer-correctness proxy (use LLM-judge/RAGAS for live models)."""
    pred_tokens = set(re.findall(r"[a-z0-9]+", prediction.lower()))
    ref_tokens = set(re.findall(r"[a-z0-9]+", reference.lower()))
    if not pred_tokens or not ref_tokens:
        return 0.0
    common = len(pred_tokens & ref_tokens)
    if common == 0:
        return 0.0
    precision = common / len(pred_tokens)
    recall = common / len(ref_tokens)
    return 2 * precision * recall / (precision + recall)


def groundedness_score(answer: str, retrieved: list[RetrievedChunk]) -> float:
    """Fraction of answer content words directly supported by retrieved passage text."""
    ans_tokens = {t for t in re.findall(r"[a-z0-9]+", answer.lower()) if len(t) > 3}
    if not ans_tokens:
        return 0.0
    ctx_tokens = {
        t for c in retrieved for t in re.findall(r"[a-z0-9]+", c.text.lower()) if len(t) > 3
    }
    return len(ans_tokens & ctx_tokens) / len(ans_tokens)


def percentile(values: list[float], pct: float) -> float:
    """Compute linear-interpolated percentile (e.g. pct=50 or pct=95)."""
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = (pct / 100.0) * (len(ordered) - 1)
    lo = math.floor(idx)
    hi = math.ceil(idx)
    if lo == hi:
        return ordered[lo]
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (idx - lo)
