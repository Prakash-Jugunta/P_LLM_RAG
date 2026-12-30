"""Idempotent ingestion pipeline: load -> clean -> chunk -> batch embed -> pgvector store."""

import logging
import time
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from rag_platform.chunking.chunker import RecursiveChunker
from rag_platform.core.interfaces import EmbeddingProvider, FileStorage
from rag_platform.db.models import Document, IngestionJob
from rag_platform.document_loader.loader import DocumentLoader
from rag_platform.observability.metrics import INGESTION_JOBS_TOTAL
from rag_platform.vector_store.pgvector_store import PgVectorStore

logger = logging.getLogger(__name__)


class IngestionPipeline:
    """Processes a stored document into indexed pgvector chunks and records job metrics."""

    def __init__(
        self,
        *,
        file_storage: FileStorage,
        loader: DocumentLoader,
        chunker: RecursiveChunker,
        embedding_provider: EmbeddingProvider,
        vector_store: PgVectorStore,
        batch_size: int = 32,
    ) -> None:
        self.file_storage = file_storage
        self.loader = loader
        self.chunker = chunker
        self.embedding_provider = embedding_provider
        self.vector_store = vector_store
        self.batch_size = batch_size

    def run_job(self, db: Session, job_id: str) -> IngestionJob:
        """Execute an IngestionJob, updating status, duration, and error fields."""
        job = db.get(IngestionJob, job_id)
        if job is None:
            raise ValueError(f"IngestionJob {job_id} not found.")

        doc = db.get(Document, job.document_id)
        if doc is None:
            raise ValueError(f"Document {job.document_id} not found.")

        started = time.perf_counter()
        job.status = "running"
        job.started_at = datetime.now(UTC)
        doc.status = "processing"
        db.commit()

        try:
            raw_bytes = self.file_storage.load(doc.storage_key)
            loaded = self.loader.load_bytes(doc.filename, raw_bytes, doc.mime_type)
            chunks = self.chunker.chunk_document(doc.id, loaded)

            embeddings: list[list[float]] = []
            for start in range(0, len(chunks), self.batch_size):
                batch_texts = [c.text for c in chunks[start : start + self.batch_size]]
                embeddings.extend(self.embedding_provider.embed_texts(batch_texts))

            stored_count = self.vector_store.upsert_chunks(
                db,
                tenant_id=doc.tenant_id,
                document_id=doc.id,
                chunks=chunks,
                embeddings=embeddings,
            )

            duration_ms = (time.perf_counter() - started) * 1000.0
            doc.status = "indexed"
            doc.page_count = loaded.page_count
            doc.chunk_count = stored_count
            doc.doc_metadata = {**(doc.doc_metadata or {}), **loaded.metadata}

            job.status = "completed"
            job.error_message = None
            job.duration_ms = round(duration_ms, 2)
            job.finished_at = datetime.now(UTC)
            db.commit()

            INGESTION_JOBS_TOTAL.labels(status="completed").inc()
            logger.info(
                "Indexed document_id=%s chunks=%d duration_ms=%.1f",
                doc.id,
                stored_count,
                duration_ms,
            )
            return job

        except Exception as exc:
            duration_ms = (time.perf_counter() - started) * 1000.0
            db.rollback()
            job = db.get(IngestionJob, job_id)
            doc = db.get(Document, job.document_id) if job else None
            if job is not None:
                job.status = "failed"
                job.retries += 1
                job.error_message = str(exc)[:1000]
                job.duration_ms = round(duration_ms, 2)
                job.finished_at = datetime.now(UTC)
            if doc is not None:
                doc.status = "failed"
            db.commit()

            INGESTION_JOBS_TOTAL.labels(status="failed").inc()
            logger.exception("Ingestion failed for job_id=%s", job_id)
            return job  # type: ignore[return-value]
