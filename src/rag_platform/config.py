"""Centralized, typed application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings.

    Using Pydantic Settings keeps configuration typed, self-documenting, and easy
    to override in tests without mutating global environment variables.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    app_env: Literal["development", "test", "production"] = "development"
    app_log_level: str = "INFO"
    app_port: int = 8000

    # Database (PostgreSQL + pgvector)
    database_url: str = "postgresql+psycopg://raguser:ragpass@localhost:5432/rag_platform"

    # Authentication
    jwt_secret_key: str = Field(
        default="dev-only-secret-change-in-production-32-chars",
        min_length=16,
    )
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60

    # File storage
    storage_backend: Literal["local", "s3"] = "local"
    local_storage_dir: Path = Path("./data/uploads")
    s3_bucket: str = ""
    s3_region: str = "us-east-1"
    s3_prefix: str = "documents/"

    # Ingestion & background jobs
    redis_url: str = ""  # Empty string -> in-process fallback (ideal for local dev/tests)
    max_upload_size_mb: int = 25
    chunk_size: int = 400
    chunk_overlap: int = 60
    embedding_batch_size: int = 32

    # Embeddings
    embedding_provider: Literal["fake", "sentence_transformers", "openai"] = "fake"
    embedding_model: str = "all-MiniLM-L6-v2"
    embedding_dimension: int = 384

    # Retrieval
    default_top_k: int = 5
    similarity_threshold: float = 0.15
    enable_reranker: bool = False
    reranker_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    rrf_k: int = 60

    # LLM Generation
    llm_provider: Literal["fake", "openai", "gemini"] = "fake"
    llm_model: str = "gpt-4o-mini"
    llm_timeout_seconds: float = 30.0
    llm_max_retries: int = 2
    llm_max_context_chars: int = 12000
    openai_api_key: str = ""
    gemini_api_key: str = ""

    # Rate limiting
    rate_limit_requests_per_minute: int = 60
    query_rate_limit_per_minute: int = 20
    upload_rate_limit_per_minute: int = 10

    # Observability
    enable_otel: bool = False
    otel_service_name: str = "rag-platform"
    enable_opik: bool = False
    opik_project_name: str = "document-intelligence-platform"

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached Settings instance for production use."""
    return Settings()
