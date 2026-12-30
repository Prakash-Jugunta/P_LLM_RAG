"""Unit tests for programmatic citation validation, abstention, and malformed LLM output."""

import json

from rag_platform.core.types import LLMResponse, RetrievedChunk
from rag_platform.generator.citations import validate_citations
from rag_platform.generator.service import GenerationService


class _StubLLM:
    def __init__(self, raw_text: str) -> None:
        self._raw = raw_text

    @property
    def model_name(self) -> str:
        return "stub-llm"

    def generate(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        return LLMResponse(
            raw_text=self._raw,
            model="stub-llm",
            prompt_tokens=10,
            completion_tokens=10,
            estimated_cost_usd=0.0,
        )


def _sample_chunk() -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id="doc1_p2_c0",
        document_id="doc1-uuid",
        filename="ml.pdf",
        page_number=2,
        text="Supervised learning uses labelled examples for classification and regression.",
        score=0.91,
        retrieval_source="hybrid",
    )


def test_validate_citations_drops_fabricated_ids() -> None:
    chunk = _sample_chunk()
    verified, dropped = validate_citations(
        [
            {"chunk_id": "doc1_p2_c0", "document_id": "wrong-id", "page": 999},
            {"chunk_id": "fabricated_99", "document_id": "x", "page": 1},
        ],
        [chunk],
    )
    assert len(verified) == 1
    assert verified[0].chunk_id == "doc1_p2_c0"
    # Authoritative metadata comes from the retrieved chunk, not the LLM output
    assert verified[0].document_id == "doc1-uuid"
    assert verified[0].page == 2
    assert dropped == ["fabricated_99"]


def test_generation_forces_abstention_when_all_citations_are_fabricated() -> None:
    bad_json = json.dumps(
        {
            "answer": "Supervised learning uses labels.",
            "citations": [{"chunk_id": "hallucinated_id", "document_id": "x", "page": 1}],
            "abstained": False,
            "reason": None,
        }
    )
    service = GenerationService(_StubLLM(bad_json))
    result = service.generate_answer("What is supervised learning?", [_sample_chunk()])
    assert result.abstained is True
    assert result.citations == []
    assert result.dropped_citation_ids == ["hallucinated_id"]


def test_generation_abstains_on_empty_retrieval() -> None:
    service = GenerationService(_StubLLM("{}"))
    result = service.generate_answer("Anything?", [])
    assert result.abstained is True
    assert result.citations == []


def test_generation_handles_malformed_json_safely() -> None:
    service = GenerationService(_StubLLM("not valid json at all"))
    result = service.generate_answer("What is supervised learning?", [_sample_chunk()])
    assert result.abstained is True
    assert "Malformed JSON" in (result.reason or "")
