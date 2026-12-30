"""GenerationService: context budgeting, LLM call, JSON parsing, and citation validation."""

import json
import logging

from rag_platform.core.interfaces import LLMProvider
from rag_platform.core.types import GenerationResult, RetrievedChunk
from rag_platform.generator.citations import validate_citations
from rag_platform.generator.prompts import SYSTEM_PROMPT, build_user_prompt

logger = logging.getLogger(__name__)


class GenerationService:
    """Orchestrates grounded answer generation with strict citation verification."""

    def __init__(self, llm_provider: LLMProvider, *, max_context_chars: int = 12000) -> None:
        self.llm_provider = llm_provider
        self.max_context_chars = max_context_chars

    def generate_answer(
        self, question: str, retrieved_chunks: list[RetrievedChunk]
    ) -> GenerationResult:
        """Generate a verified answer or explicitly abstain when evidence is missing."""
        if not retrieved_chunks:
            return GenerationResult(
                answer="I could not find any relevant passages in your authorized documents.",
                citations=[],
                abstained=True,
                reason="No passages met the retrieval threshold.",
                dropped_citation_ids=[],
                model=self.llm_provider.model_name,
                prompt_tokens=0,
                completion_tokens=0,
                estimated_cost_usd=0.0,
            )

        user_prompt, included_chunks = build_user_prompt(
            question, retrieved_chunks, max_context_chars=self.max_context_chars
        )
        llm_resp = self.llm_provider.generate(SYSTEM_PROMPT, user_prompt)
        parsed = self._parse_json(llm_resp.raw_text)

        if parsed is None:
            logger.warning("LLM returned malformed JSON; forcing safe abstention.")
            return GenerationResult(
                answer="I could not produce a verified answer due to a malformed model response.",
                citations=[],
                abstained=True,
                reason="Malformed JSON output from LLM provider.",
                dropped_citation_ids=[],
                model=llm_resp.model,
                prompt_tokens=llm_resp.prompt_tokens,
                completion_tokens=llm_resp.completion_tokens,
                estimated_cost_usd=llm_resp.estimated_cost_usd,
            )

        abstained = bool(parsed.get("abstained", False))
        reason = parsed.get("reason")
        answer = str(parsed.get("answer", "")).strip()
        raw_citations = parsed.get("citations") or []

        verified, dropped = validate_citations(raw_citations, included_chunks)

        if not abstained and not verified:
            abstained = True
            reason = (
                "All model citations were invalid or missing."
                if dropped
                else "Model did not provide any verifiable citations."
            )
            answer = (
                "I cannot provide a verified answer because no valid source citations were found."
            )

        return GenerationResult(
            answer=answer,
            citations=verified,
            abstained=abstained,
            reason=str(reason) if reason else None,
            dropped_citation_ids=dropped,
            model=llm_resp.model,
            prompt_tokens=llm_resp.prompt_tokens,
            completion_tokens=llm_resp.completion_tokens,
            estimated_cost_usd=llm_resp.estimated_cost_usd,
        )

    @staticmethod
    def _parse_json(raw_text: str) -> dict | None:
        text = raw_text.strip()
        fence = "\x60\x60\x60"
        if text.startswith(fence):
            lines = text.splitlines()
            text = "\n".join(lines[1:-1] if lines[-1].strip().startswith(fence) else lines[1:])
        try:
            data = json.loads(text)
            return data if isinstance(data, dict) else None
        except json.JSONDecodeError:
            return None
