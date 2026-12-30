"""Pydantic request/response models and consistent error envelope."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class ErrorResponse(BaseModel):
    error_code: str
    message: str
    request_id: str
    details: dict[str, Any] = Field(default_factory=dict)


# --- Auth ---
class RegisterRequest(BaseModel):
    tenant_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    role: Literal["member", "admin"] = "member"


class LoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    tenant_id: str
    role: str


class UserResponse(BaseModel):
    id: str
    tenant_id: str
    email: str
    role: str


# --- Documents ---
class DocumentResponse(BaseModel):
    id: str
    filename: str
    mime_type: str
    size_bytes: int
    visibility: str
    status: str
    page_count: int
    chunk_count: int
    deduplicated: bool = False
    latest_job_id: str | None = None
    created_at: datetime


class DocumentListResponse(BaseModel):
    items: list[DocumentResponse]
    total: int
    limit: int
    offset: int


class IngestionJobResponse(BaseModel):
    id: str
    document_id: str
    status: str
    retries: int
    error_message: str | None
    duration_ms: float | None
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime


# --- Query ---
class QueryRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=2000)
    retrieval_mode: Literal["dense", "keyword", "hybrid"] = "hybrid"
    top_k: int = Field(default=5, ge=1, le=20)
    similarity_threshold: float | None = Field(default=None, ge=0.0, le=1.0)
    use_reranker: bool = False
    document_ids: list[str] | None = None
    filename: str | None = None


class CitationResponse(BaseModel):
    chunk_id: str
    document_id: str
    page: int


class RetrievedPassageResponse(BaseModel):
    chunk_id: str
    document_id: str
    filename: str
    page_number: int
    score: float
    retrieval_source: str
    excerpt: str


class QueryResponse(BaseModel):
    request_id: str
    answer: str
    citations: list[CitationResponse]
    abstained: bool
    reason: str | None
    dropped_citation_ids: list[str]
    passages: list[RetrievedPassageResponse]
    model: str
    prompt_tokens: int
    completion_tokens: int
    estimated_cost_usd: float
    latency_ms: float
