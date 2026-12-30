"""Protocol interfaces defining clean boundaries between subsystems.

Using typing.Protocol (structural subtyping) avoids rigid inheritance trees
while making dependency injection and offline fake providers trivial to write.
"""

from typing import Protocol, runtime_checkable

from rag_platform.core.types import LLMResponse, RetrievedChunk


@runtime_checkable
class EmbeddingProvider(Protocol):
    """Converts text into fixed-dimension dense vectors."""

    @property
    def dimension(self) -> int: ...

    @property
    def model_name(self) -> str: ...

    def embed_texts(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self, query: str) -> list[float]: ...


@runtime_checkable
class LLMProvider(Protocol):
    """Generates a completion from separated system and user prompts."""

    @property
    def model_name(self) -> str: ...

    def generate(self, system_prompt: str, user_prompt: str) -> LLMResponse: ...


@runtime_checkable
class Reranker(Protocol):
    """Re-scores and reorders retrieved chunks for a given query."""

    def rerank(
        self, query: str, chunks: list[RetrievedChunk], top_k: int
    ) -> list[RetrievedChunk]: ...


@runtime_checkable
class FileStorage(Protocol):
    """Stores and deletes raw uploaded document bytes."""

    def save(self, storage_key: str, data: bytes) -> str: ...

    def load(self, storage_key: str) -> bytes: ...

    def delete(self, storage_key: str) -> None: ...
