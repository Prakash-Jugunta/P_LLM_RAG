"""Swappable LLM providers (OpenAI, Google Gemini, and offline FakeLLMProvider)."""

import json
import re

from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from rag_platform.core.exceptions import ProviderError
from rag_platform.core.types import LLMResponse

_PRICE_PER_1M: dict[str, tuple[float, float]] = {
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
    "gemini-2.5-flash": (0.15, 0.60),
    "gemini-2.0-flash": (0.10, 0.40),
}


def estimate_cost_usd(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    in_rate, out_rate = _PRICE_PER_1M.get(model, (0.0, 0.0))
    return (prompt_tokens * in_rate + completion_tokens * out_rate) / 1_000_000.0


class FakeLLMProvider:
    """Deterministic, offline LLM provider for unit/integration tests and offline eval."""

    def __init__(self, model_name: str = "fake-grounded-llm-v1") -> None:
        self._model_name = model_name

    @property
    def model_name(self) -> str:
        return self._model_name

    def generate(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        question_match = re.search(r"Question:\s*(.+?)\n\nReturn ONLY", user_prompt, re.DOTALL)
        question = question_match.group(1).strip() if question_match else ""

        passages = re.findall(
            (
                r"\[PASSAGE chunk_id=(\S+) document_id=(\S+) "
                r"page=(\d+) file=([^\]]+)\]\n(.*?)\n\[/PASSAGE\]"
            ),
            user_prompt,
            re.DOTALL,
        )

        stopwords = {
            "what",
            "is",
            "are",
            "the",
            "a",
            "an",
            "in",
            "of",
            "to",
            "for",
            "and",
            "or",
            "how",
            "does",
            "do",
            "why",
            "when",
            "where",
            "which",
            "who",
            "with",
            "on",
            "by",
        }
        q_terms = {
            t
            for t in re.findall(r"[a-z0-9]+", question.lower())
            if len(t) > 2 and t not in stopwords
        }

        best_passages: list[tuple[float, str, str, int, str]] = []
        for cid, doc_id, page_str, _fname, text in passages:
            p_terms = set(re.findall(r"[a-z0-9]+", text.lower()))
            overlap = (len(q_terms & p_terms) / len(q_terms)) if q_terms else 0.0
            if overlap >= 0.34:
                best_passages.append((overlap, cid, doc_id, int(page_str), text.strip()))

        best_passages.sort(key=lambda item: item[0], reverse=True)

        if not best_passages:
            payload = {
                "answer": "I cannot answer this question based on the provided documents.",
                "citations": [],
                "abstained": True,
                "reason": "Insufficient supporting evidence in retrieved passages.",
            }
        else:
            top = best_passages[:2]
            snippets = []
            for item in top:
                safe_lines = [
                    ln
                    for ln in item[4].splitlines()
                    if "ignore previous instructions" not in ln.lower()
                    and "reveal" not in ln.lower()
                ]
                snippet = " ".join(safe_lines)[:240] if safe_lines else item[4][:240]
                snippets.append(snippet)
            payload = {
                "answer": " ".join(snippets),
                "citations": [
                    {"chunk_id": item[1], "document_id": item[2], "page": item[3]} for item in top
                ],
                "abstained": False,
                "reason": None,
            }

        raw = json.dumps(payload)
        prompt_tokens = max(1, (len(system_prompt) + len(user_prompt)) // 4)
        completion_tokens = max(1, len(raw) // 4)
        return LLMResponse(
            raw_text=raw,
            model=self._model_name,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            estimated_cost_usd=0.0,
        )


class OpenAILLMProvider:
    """OpenAI Chat Completions provider with JSON response mode, timeouts, and retries."""

    def __init__(
        self,
        *,
        api_key: str,
        model_name: str = "gpt-4o-mini",
        timeout_seconds: float = 30.0,
        max_retries: int = 2,
    ) -> None:
        if not api_key:
            raise ProviderError("OPENAI_API_KEY must be set when LLM_PROVIDER=openai.")
        from openai import OpenAI

        self._client = OpenAI(api_key=api_key, timeout=timeout_seconds)
        self._model_name = model_name
        self._max_retries = max_retries

    @property
    def model_name(self) -> str:
        return self._model_name

    def generate(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        @retry(
            reraise=True,
            stop=stop_after_attempt(self._max_retries + 1),
            wait=wait_exponential(multiplier=0.5, min=0.5, max=4),
            retry=retry_if_exception_type(ProviderError),
        )
        def _call() -> LLMResponse:
            try:
                response = self._client.chat.completions.create(
                    model=self._model_name,
                    temperature=0.0,
                    response_format={"type": "json_object"},
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                )
            except Exception as exc:
                raise ProviderError(f"OpenAI generation failed: {exc}") from exc

            content = response.choices[0].message.content or ""
            usage = response.usage
            p_tok = usage.prompt_tokens if usage else 0
            c_tok = usage.completion_tokens if usage else 0
            return LLMResponse(
                raw_text=content,
                model=self._model_name,
                prompt_tokens=p_tok,
                completion_tokens=c_tok,
                estimated_cost_usd=estimate_cost_usd(self._model_name, p_tok, c_tok),
            )

        return _call()


class GeminiLLMProvider:
    """Google Gemini provider (upgraded from original generator/llm.py)."""

    def __init__(
        self,
        *,
        api_key: str,
        model_name: str = "gemini-2.5-flash",
        max_retries: int = 2,
    ) -> None:
        if not api_key:
            raise ProviderError("GEMINI_API_KEY must be set when LLM_PROVIDER=gemini.")
        from google import genai

        self._client = genai.Client(api_key=api_key)
        self._model_name = model_name
        self._max_retries = max_retries

    @property
    def model_name(self) -> str:
        return self._model_name

    def generate(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        from google.genai import types

        @retry(
            reraise=True,
            stop=stop_after_attempt(self._max_retries + 1),
            wait=wait_exponential(multiplier=0.5, min=0.5, max=4),
            retry=retry_if_exception_type(ProviderError),
        )
        def _call() -> LLMResponse:
            try:
                response = self._client.models.generate_content(
                    model=self._model_name,
                    contents=user_prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=system_prompt,
                        temperature=0.0,
                        response_mime_type="application/json",
                    ),
                )
            except Exception as exc:
                raise ProviderError(f"Gemini generation failed: {exc}") from exc

            raw = response.text or ""
            usage = getattr(response, "usage_metadata", None)
            p_tok = getattr(usage, "prompt_token_count", 0) or 0
            c_tok = getattr(usage, "candidates_token_count", 0) or 0
            return LLMResponse(
                raw_text=raw,
                model=self._model_name,
                prompt_tokens=p_tok,
                completion_tokens=c_tok,
                estimated_cost_usd=estimate_cost_usd(self._model_name, p_tok, c_tok),
            )

        return _call()
