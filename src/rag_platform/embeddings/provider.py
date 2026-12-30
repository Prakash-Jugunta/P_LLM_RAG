"""Concrete implementations of the EmbeddingProvider protocol."""

import hashlib
import math
import re

from rag_platform.core.exceptions import ProviderError


class FakeEmbeddingProvider:
    """Deterministic, offline feature-hashing embedder for tests and local evaluation.

    Hashes word unigrams and bigrams into a normalized unit vector so texts that
    share vocabulary produce meaningful cosine similarity without downloading models.
    """

    def __init__(self, dimension: int = 384, model_name: str = "fake-hash-embedder-v1") -> None:
        self._dimension = dimension
        self._model_name = model_name

    @property
    def dimension(self) -> int:
        return self._dimension

    @property
    def model_name(self) -> str:
        return self._model_name

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(text) for text in texts]

    def embed_query(self, query: str) -> list[float]:
        return self._embed_one(query)

    def _embed_one(self, text: str) -> list[float]:
        vec = [0.0] * self._dimension
        tokens = re.findall(r"[a-z0-9]+", text.lower())
        if not tokens:
            return vec

        # Unigrams + bigrams capture both individual terms and short phrases
        features = list(tokens) + [f"{tokens[i]}_{tokens[i + 1]}" for i in range(len(tokens) - 1)]
        for feat in features:
            digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
            idx = int.from_bytes(digest[:4], "little") % self._dimension
            sign = 1.0 if (digest[4] & 1) == 0 else -1.0
            vec[idx] += sign

        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 0:
            vec = [v / norm for v in vec]
        return vec


class SentenceTransformerEmbeddingProvider:
    """Local HuggingFace SentenceTransformers provider (mirrors original EmbeddingModel)."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2", dimension: int = 384) -> None:
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise ProviderError(
                "sentence-transformers is not installed. Run: pip install -e '.[local-models]'"
            ) from exc

        self._model_name = model_name
        self._model = SentenceTransformer(model_name)
        self._dimension = dimension

    @property
    def dimension(self) -> int:
        return self._dimension

    @property
    def model_name(self) -> str:
        return self._model_name

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        vectors = self._model.encode(texts, normalize_embeddings=True)
        return [v.tolist() for v in vectors]

    def embed_query(self, query: str) -> list[float]:
        return self.embed_texts([query])[0]


class OpenAIEmbeddingProvider:
    """OpenAI Embeddings API provider with fixed output dimensions."""

    def __init__(
        self, api_key: str, model_name: str = "text-embedding-3-small", dimension: int = 384
    ) -> None:
        if not api_key:
            raise ProviderError("OPENAI_API_KEY must be set when EMBEDDING_PROVIDER=openai.")
        from openai import OpenAI

        self._client = OpenAI(api_key=api_key)
        self._model_name = model_name
        self._dimension = dimension

    @property
    def dimension(self) -> int:
        return self._dimension

    @property
    def model_name(self) -> str:
        return self._model_name

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        try:
            response = self._client.embeddings.create(
                model=self._model_name,
                input=texts,
                dimensions=self._dimension,
            )
            return [item.embedding for item in response.data]
        except Exception as exc:
            raise ProviderError(f"OpenAI embedding call failed: {exc}") from exc

    def embed_query(self, query: str) -> list[float]:
        return self.embed_texts([query])[0]
