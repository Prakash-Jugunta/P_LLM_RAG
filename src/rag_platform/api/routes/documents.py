"""Document management endpoints: upload, list, get, status, re-index, and cascading delete."""

from typing import Literal

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from rag_platform.api.deps import AppContainer, get_container, get_current_user, get_db
from rag_platform.api.schemas import (
    DocumentListResponse,
    DocumentResponse,
    IngestionJobResponse,
)
from rag_platform.auth.dependencies import ensure_document_access
from rag_platform.core.exceptions import NotFoundError
from rag_platform.db.models import AuditLog, Document, IngestionJob, User
from rag_platform.document_loader.validator import compute_content_hash, validate_upload

router = APIRouter(prefix="/documents", tags=["documents"])


def _to_document_response(
    doc: Document, *, deduplicated: bool = False, latest_job_id: str | None = None
) -> DocumentResponse:
    return DocumentResponse(
        id=doc.id,
        filename=doc.filename,
        mime_type=doc.mime_type,
        size_bytes=doc.size_bytes,
        visibility=doc.visibility,
        status=doc.status,
        page_count=doc.page_count,
        chunk_count=doc.chunk_count,
        deduplicated=deduplicated,
        latest_job_id=latest_job_id,
        created_at=doc.created_at,
    )


@router.post("", response_model=DocumentResponse, status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    visibility: Literal["private", "tenant"] = Form("private"),
    container: AppContainer = Depends(get_container),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentResponse:
    """Validate, deduplicate by SHA-256 hash, store raw bytes, and trigger ingestion."""
    container.rate_limiter.check(
        f"upload:{user.id}", container.settings.upload_rate_limit_per_minute
    )

    filename = file.filename or "untitled"
    data = await file.read()
    mime_type = validate_upload(
        filename, data, max_size_bytes=container.settings.max_upload_size_bytes
    )
    content_hash = compute_content_hash(data)

    # Idempotent deduplication within the same tenant
    existing = db.scalar(
        select(Document).where(
            Document.tenant_id == user.tenant_id,
            Document.content_hash == content_hash,
        )
    )
    if existing is not None:
        ensure_document_access(user, existing, write=False)
        latest_job = db.scalar(
            select(IngestionJob)
            .where(IngestionJob.document_id == existing.id)
            .order_by(IngestionJob.created_at.desc())
        )
        return _to_document_response(
            existing, deduplicated=True, latest_job_id=latest_job.id if latest_job else None
        )

    doc = Document(
        tenant_id=user.tenant_id,
        owner_id=user.id,
        filename=filename,
        mime_type=mime_type,
        size_bytes=len(data),
        content_hash=content_hash,
        storage_key="",
        visibility=visibility,
        status="pending",
    )
    db.add(doc)
    db.flush()

    storage_key = f"{user.tenant_id}/{doc.id}/{filename}"
    container.file_storage.save(storage_key, data)
    doc.storage_key = storage_key

    job = IngestionJob(tenant_id=user.tenant_id, document_id=doc.id, status="queued")
    db.add(job)
    db.add(
        AuditLog(
            tenant_id=user.tenant_id,
            user_id=user.id,
            action="document.upload",
            resource_type="document",
            resource_id=doc.id,
            details={"filename": filename, "size_bytes": len(data), "visibility": visibility},
        )
    )
    db.commit()

    container.ingestion_dispatcher.dispatch(db, job.id)
    db.refresh(doc)
    return _to_document_response(doc, deduplicated=False, latest_job_id=job.id)


@router.get("", response_model=DocumentListResponse)
def list_documents(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentListResponse:
    """List documents visible to the current user with pagination."""
    filters = [Document.tenant_id == user.tenant_id]
    if user.role != "admin":
        filters.append(or_(Document.owner_id == user.id, Document.visibility == "tenant"))

    total = db.scalar(select(func.count(Document.id)).where(*filters)) or 0
    rows = db.scalars(
        select(Document)
        .where(*filters)
        .order_by(Document.created_at.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return DocumentListResponse(
        items=[_to_document_response(doc) for doc in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{document_id}", response_model=DocumentResponse)
def get_document(
    document_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentResponse:
    doc = db.get(Document, document_id)
    if doc is None:
        raise NotFoundError(f"Document '{document_id}' not found.")
    ensure_document_access(user, doc, write=False)
    latest_job = db.scalar(
        select(IngestionJob)
        .where(IngestionJob.document_id == doc.id)
        .order_by(IngestionJob.created_at.desc())
    )
    return _to_document_response(doc, latest_job_id=latest_job.id if latest_job else None)


@router.get("/{document_id}/status", response_model=IngestionJobResponse)
def get_document_status(
    document_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> IngestionJobResponse:
    """Return the latest ingestion job status, duration, and any failure details."""
    doc = db.get(Document, document_id)
    if doc is None:
        raise NotFoundError(f"Document '{document_id}' not found.")
    ensure_document_access(user, doc, write=False)

    job = db.scalar(
        select(IngestionJob)
        .where(IngestionJob.document_id == doc.id)
        .order_by(IngestionJob.created_at.desc())
    )
    if job is None:
        raise NotFoundError(f"No ingestion job found for document '{document_id}'.")

    return IngestionJobResponse(
        id=job.id,
        document_id=job.document_id,
        status=job.status,
        retries=job.retries,
        error_message=job.error_message,
        duration_ms=job.duration_ms,
        started_at=job.started_at,
        finished_at=job.finished_at,
        created_at=job.created_at,
    )


@router.post("/{document_id}/reindex", response_model=IngestionJobResponse, status_code=202)
def reindex_document(
    document_id: str,
    container: AppContainer = Depends(get_container),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> IngestionJobResponse:
    """Trigger a fresh chunking + embedding pass for an existing document."""
    doc = db.get(Document, document_id)
    if doc is None:
        raise NotFoundError(f"Document '{document_id}' not found.")
    ensure_document_access(user, doc, write=True)

    job = IngestionJob(tenant_id=user.tenant_id, document_id=doc.id, status="queued")
    db.add(job)
    db.commit()

    container.ingestion_dispatcher.dispatch(db, job.id)
    db.refresh(job)
    return IngestionJobResponse(
        id=job.id,
        document_id=job.document_id,
        status=job.status,
        retries=job.retries,
        error_message=job.error_message,
        duration_ms=job.duration_ms,
        started_at=job.started_at,
        finished_at=job.finished_at,
        created_at=job.created_at,
    )


@router.delete("/{document_id}", status_code=204)
def delete_document(
    document_id: str,
    container: AppContainer = Depends(get_container),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Delete a document and cascade removal across raw file storage, chunks, and jobs."""
    doc = db.get(Document, document_id)
    if doc is None:
        raise NotFoundError(f"Document '{document_id}' not found.")
    ensure_document_access(user, doc, write=True)

    storage_key = doc.storage_key
    db.delete(doc)
    db.add(
        AuditLog(
            tenant_id=user.tenant_id,
            user_id=user.id,
            action="document.delete",
            resource_type="document",
            resource_id=document_id,
            details={"filename": doc.filename},
        )
    )
    db.commit()

    # Remove the underlying blob after the DB transaction succeeds
    if storage_key:
        container.file_storage.delete(storage_key)
