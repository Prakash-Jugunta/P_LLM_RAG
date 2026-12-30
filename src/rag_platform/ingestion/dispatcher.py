"""Dispatches ingestion jobs to Celery+Redis or runs them in-process when Redis is absent."""

from sqlalchemy.orm import Session

from rag_platform.ingestion.pipeline import IngestionPipeline


class IngestionDispatcher:
    """Allows seamless switching between async Celery workers and in-process execution."""

    def __init__(self, *, pipeline: IngestionPipeline, redis_url: str = "") -> None:
        self.pipeline = pipeline
        self.redis_url = redis_url

    def dispatch(self, db: Session, job_id: str) -> str:
        """Enqueue a job on Celery when REDIS_URL is configured; otherwise run synchronously."""
        if self.redis_url:
            from rag_platform.ingestion.tasks import ingest_document_task

            ingest_document_task.delay(job_id)
            return "queued"

        job = self.pipeline.run_job(db, job_id)
        return job.status
