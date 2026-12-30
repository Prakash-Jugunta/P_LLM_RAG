"""Retriever orchestrating dense, keyword, and hybrid RRF search + optional reranking."""

from typing import Literal

from sqlalchemy.orm import Session

from rag_platform.core.interfaces import EmbeddingProvider, Reranker
from rag_platform.core.types import RetrievedChunk
from rag_platform.retriever.reranker import NoOpReranker
from rag_platform.vector_store.pgvector_store import PgVectorStore

RetrievalMode = Literal["dense", "keyword", "hybrid"]


class Retriever:
    """High-level retrieval service injected into API routes and the evaluation harness."""

    def __init__(
        self,
        *,
        embedding_provider: EmbeddingProvider,
        vector_store: PgVectorStore,
        reranker: Reranker | None = None,
        rrf_k: int = 60,
        similarity_threshold: float = 0.15,
    ) -> None:
        self.embedding_provider = embedding_provider
        self.vector_store = vector_store
        self.reranker = reranker or NoOpReranker()
        self.rrf_k = rrf_k
        self.similarity_threshold = similarity_threshold

    def retrieve(
        self,
        db: Session,
        *,
        query: str,
        tenant_id: str,
        user_id: str,
        is_admin: bool = False,
        mode: RetrievalMode = "hybrid",
        top_k: int = 5,
        similarity_threshold: float | None = None,
        use_reranker: bool = False,
        document_ids: list[str] | None = None,
        filename: str | None = None,
    ) -> list[RetrievedChunk]:
        """Retrieve relevant chunks while strictly enforcing tenant and ACL filters in SQL."""
        threshold = (
            self.similarity_threshold if similarity_threshold is None else similarity_threshold
        )
        # Fetch extra candidates when reranking so the reranker has room to promote better passages
        candidate_k = top_k * 3 if use_reranker else top_k

        if mode == "dense":
            query_vec = self.embedding_provider.embed_query(query)
            candidates = self.vector_store.search_dense(
                db,
                query_embedding=query_vec,
                tenant_id=tenant_id,
                user_id=user_id,
                is_admin=is_admin,
                top_k=candidate_k,
                similarity_threshold=threshold,
                document_ids=document_ids,
                filename=filename,
            )
        elif mode == "keyword":
            candidates = self.vector_store.search_keyword(
                db,
                query_text=query,
                tenant_id=tenant_id,
                user_id=user_id,
                is_admin=is_admin,
                top_k=candidate_k,
                document_ids=document_ids,
                filename=filename,
            )
        else:
            query_vec = self.embedding_provider.embed_query(query)
            dense = self.vector_store.search_dense(
                db,
                query_embedding=query_vec,
                tenant_id=tenant_id,
                user_id=user_id,
                is_admin=is_admin,
                top_k=candidate_k,
                similarity_threshold=threshold,
                document_ids=document_ids,
                filename=filename,
            )
            keyword = self.vector_store.search_keyword(
                db,
                query_text=query,
                tenant_id=tenant_id,
                user_id=user_id,
                is_admin=is_admin,
                top_k=candidate_k,
                document_ids=document_ids,
                filename=filename,
            )
            candidates = self.vector_store.fuse_rrf(
                dense, keyword, rrf_k=self.rrf_k, top_k=candidate_k
            )

        if not candidates:
            return []

        if use_reranker:
            return self.reranker.rerank(query, candidates, top_k=top_k)
        return candidates[:top_k]
