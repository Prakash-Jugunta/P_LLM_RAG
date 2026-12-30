"""Factory for creating the configured EmbeddingProvider."""

from rag_platform.config import Settings
from rag_platform.core.interfaces import EmbeddingProvider
from rag_platform.embeddings.provider import (
    FakeEmbeddingProvider,
    OpenAIEmbeddingProvider,
    SentenceTransformerEmbeddingProvider,
)


def create_embedding_provider(settings: Settings) -> EmbeddingProvider:
    if settings.embedding_provider == "openai":
        return OpenAIEmbeddingProvider(
            api_key=settings.openai_api_key,
            model_name=settings.embedding_model,
            dimension=settings.embedding_dimension,
        )
    if settings.embedding_provider == "sentence_transformers":
        return SentenceTransformerEmbeddingProvider(
            model_name=settings.embedding_model,
            dimension=settings.embedding_dimension,
        )
    return FakeEmbeddingProvider(dimension=settings.embedding_dimension)
