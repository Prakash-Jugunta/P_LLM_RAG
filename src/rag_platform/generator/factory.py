"""Factory for creating the configured LLMProvider."""

from rag_platform.config import Settings
from rag_platform.core.interfaces import LLMProvider
from rag_platform.generator.providers import (
    FakeLLMProvider,
    GeminiLLMProvider,
    OpenAILLMProvider,
)


def create_llm_provider(settings: Settings) -> LLMProvider:
    if settings.llm_provider == "openai":
        return OpenAILLMProvider(
            api_key=settings.openai_api_key,
            model_name=settings.llm_model,
            timeout_seconds=settings.llm_timeout_seconds,
            max_retries=settings.llm_max_retries,
        )
    if settings.llm_provider == "gemini":
        return GeminiLLMProvider(
            api_key=settings.gemini_api_key,
            model_name=settings.llm_model,
            max_retries=settings.llm_max_retries,
        )
    return FakeLLMProvider()
