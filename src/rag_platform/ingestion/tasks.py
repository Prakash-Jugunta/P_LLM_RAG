"""Celery application and background ingestion task."""

from celery import Celery

from rag_platform.chunking.chunker import RecursiveChunker
from rag_platform.config import get_settings
from rag_platform.db.session import create_db_engine, create_session_factory
from rag_platform.document_loader.loader import DocumentLoader
from rag_platform.embeddings.factory import create_embedding_provider
from rag_platform.ingestion.pipeline import IngestionPipeline
from rag_platform.storage.factory import create_file_storage
from rag_platform.vector_store.pgvector_store import PgVectorStore

settings = get_settings()
broker = settings.redis_url or "memory://"
celery_app = Celery("rag_platform", broker=broker, backend=broker)


@celery_app.task(name="rag_platform.ingest_document", max_retries=3)
def ingest_document_task(job_id: str) -> str:
    """Celery worker entry point for asynchronous document ingestion."""
    cfg = get_settings()
    engine = create_db_engine(cfg.database_url)
    session_factory = create_session_factory(engine)
    pipeline = IngestionPipeline(
        file_storage=create_file_storage(cfg),
        loader=DocumentLoader(),
        chunker=RecursiveChunker(chunk_size=cfg.chunk_size, chunk_overlap=cfg.chunk_overlap),
        embedding_provider=create_embedding_provider(cfg),
        vector_store=PgVectorStore(),
        batch_size=cfg.embedding_batch_size,
    )
    with session_factory() as db:
        job = pipeline.run_job(db, job_id)
        return job.status
