"""PostgreSQL + pgvector vector store with full-text search and RRF hybrid fusion.

Replaces the original in-memory FAISS VectorStore with persistent Postgres storage.
Critically, tenant_id and document ACL checks are applied IN SQL BEFORE top-k
ranking so a user can never retrieve passages from unauthorized documents.
"""

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from rag_platform.core.types import ChunkData, RetrievedChunk
from rag_platform.db.models import Chunk, Document


class PgVectorStore:
    """Stores, deletes, and searches document chunks in PostgreSQL + pgvector."""

    def upsert_chunks(
        self,
        db: Session,
        *,
        tenant_id: str,
        document_id: str,
        chunks: list[ChunkData],
        embeddings: list[list[float]],
    ) -> int:
        """Replace all chunks for a document atomically (supports clean re-indexing)."""
        db.execute(
            delete(Chunk).where(Chunk.tenant_id == tenant_id, Chunk.document_id == document_id)
        )
        rows = [
            Chunk(
                id=chunk.chunk_id,
                tenant_id=tenant_id,
                document_id=document_id,
                chunk_index=chunk.chunk_index,
                page_number=chunk.page_number,
                text=chunk.text,
                token_estimate=chunk.token_estimate,
                embedding=vector,
                search_vector=func.to_tsvector("english", chunk.text),
                chunk_metadata=chunk.metadata,
            )
            for chunk, vector in zip(chunks, embeddings, strict=True)
        ]
        db.add_all(rows)
        db.flush()
        return len(rows)

    def delete_document_chunks(self, db: Session, *, tenant_id: str, document_id: str) -> None:
        db.execute(
            delete(Chunk).where(Chunk.tenant_id == tenant_id, Chunk.document_id == document_id)
        )

    def _acl_filters(
        self,
        *,
        tenant_id: str,
        user_id: str,
        is_admin: bool,
        document_ids: list[str] | None = None,
        filename: str | None = None,
    ) -> list:
        """Build SQL WHERE clauses enforcing tenant isolation, ACLs, and metadata filters."""
        clauses = [
            Chunk.tenant_id == tenant_id,
            Document.tenant_id == tenant_id,
            Document.status == "indexed",
        ]
        if not is_admin:
            clauses.append(or_(Document.owner_id == user_id, Document.visibility == "tenant"))
        if document_ids:
            clauses.append(Document.id.in_(document_ids))
        if filename:
            clauses.append(Document.filename == filename)
        return clauses

    def search_dense(
        self,
        db: Session,
        *,
        query_embedding: list[float],
        tenant_id: str,
        user_id: str,
        is_admin: bool,
        top_k: int = 5,
        similarity_threshold: float = 0.0,
        document_ids: list[str] | None = None,
        filename: str | None = None,
    ) -> list[RetrievedChunk]:
        """Cosine-similarity dense vector search using pgvector (<=> operator)."""
        similarity_expr = (1.0 - Chunk.embedding.cosine_distance(query_embedding)).label("score")
        filters = self._acl_filters(
            tenant_id=tenant_id,
            user_id=user_id,
            is_admin=is_admin,
            document_ids=document_ids,
            filename=filename,
        )
        stmt = (
            select(Chunk, Document.filename, similarity_expr)
            .join(Document, Chunk.document_id == Document.id)
            .where(*filters)
            .order_by(Chunk.embedding.cosine_distance(query_embedding))
            .limit(top_k)
        )
        rows = db.execute(stmt).all()
        results: list[RetrievedChunk] = []
        for chunk, doc_filename, score in rows:
            score_f = float(score)
            if score_f < similarity_threshold:
                continue
            results.append(
                RetrievedChunk(
                    chunk_id=chunk.id,
                    document_id=chunk.document_id,
                    filename=doc_filename,
                    page_number=chunk.page_number,
                    text=chunk.text,
                    score=score_f,
                    retrieval_source="dense",
                    metadata=chunk.chunk_metadata or {},
                )
            )
        return results

    def search_keyword(
        self,
        db: Session,
        *,
        query_text: str,
        tenant_id: str,
        user_id: str,
        is_admin: bool,
        top_k: int = 5,
        document_ids: list[str] | None = None,
        filename: str | None = None,
    ) -> list[RetrievedChunk]:
        """PostgreSQL full-text keyword search using GIN-indexed tsvector."""
        ts_query = func.websearch_to_tsquery("english", query_text)
        rank_expr = func.ts_rank_cd(Chunk.search_vector, ts_query).label("rank")
        filters = self._acl_filters(
            tenant_id=tenant_id,
            user_id=user_id,
            is_admin=is_admin,
            document_ids=document_ids,
            filename=filename,
        )
        stmt = (
            select(Chunk, Document.filename, rank_expr)
            .join(Document, Chunk.document_id == Document.id)
            .where(*filters, Chunk.search_vector.op("@@")(ts_query))
            .order_by(rank_expr.desc())
            .limit(top_k)
        )
        rows = db.execute(stmt).all()
        return [
            RetrievedChunk(
                chunk_id=chunk.id,
                document_id=chunk.document_id,
                filename=doc_filename,
                page_number=chunk.page_number,
                text=chunk.text,
                score=float(rank),
                retrieval_source="keyword",
                metadata=chunk.chunk_metadata or {},
            )
            for chunk, doc_filename, rank in rows
        ]

    @staticmethod
    def fuse_rrf(
        dense_results: list[RetrievedChunk],
        keyword_results: list[RetrievedChunk],
        *,
        rrf_k: int = 60,
        top_k: int = 5,
    ) -> list[RetrievedChunk]:
        """Reciprocal Rank Fusion combines dense and keyword rankings without score calibration.

        RRF score(d) = sum(1 / (rrf_k + rank_i(d))) across ranked lists.
        """
        scores: dict[str, float] = {}
        chunks_by_id: dict[str, RetrievedChunk] = {}

        for result_list in (dense_results, keyword_results):
            for rank, item in enumerate(result_list, start=1):
                scores[item.chunk_id] = scores.get(item.chunk_id, 0.0) + 1.0 / (rrf_k + rank)
                chunks_by_id.setdefault(item.chunk_id, item)

        ranked_ids = sorted(scores, key=lambda cid: scores[cid], reverse=True)[:top_k]
        return [
            RetrievedChunk(
                chunk_id=chunks_by_id[cid].chunk_id,
                document_id=chunks_by_id[cid].document_id,
                filename=chunks_by_id[cid].filename,
                page_number=chunks_by_id[cid].page_number,
                text=chunks_by_id[cid].text,
                score=scores[cid],
                retrieval_source="hybrid",
                metadata=chunks_by_id[cid].metadata,
            )
            for cid in ranked_ids
        ]
