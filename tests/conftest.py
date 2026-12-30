"""Shared pytest fixtures backed by PostgreSQL + pgvector and offline fake providers."""

import os
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from rag_platform.api.app import create_app
from rag_platform.api.deps import build_container
from rag_platform.config import Settings
from rag_platform.db.models import Base

TEST_DB_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://raguser:ragpass@localhost:5432/rag_platform_test",
)


@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    return Settings(
        app_env="test",
        database_url=TEST_DB_URL,
        jwt_secret_key="test-secret-key-at-least-32-bytes-long",
        storage_backend="local",
        local_storage_dir=tmp_path / "uploads",
        redis_url="",
        embedding_provider="fake",
        llm_provider="fake",
        chunk_size=350,
        chunk_overlap=50,
        similarity_threshold=0.05,
        upload_rate_limit_per_minute=100,
        query_rate_limit_per_minute=100,
    )


@pytest.fixture
def client(test_settings: Settings) -> Generator[TestClient, None, None]:
    """Provide an isolated FastAPI TestClient with a clean Postgres+pgvector schema per test."""
    container = build_container(test_settings)
    with container.engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.drop_all(container.engine)
    Base.metadata.create_all(container.engine)

    app = create_app(test_settings, container=container)
    with TestClient(app) as tc:
        yield tc

    Base.metadata.drop_all(container.engine)
    container.engine.dispose()


def register_and_headers(
    client: TestClient,
    *,
    tenant: str,
    email: str,
    password: str = "StrongPass123!",
    role: str = "member",
) -> tuple[dict[str, str], dict]:
    resp = client.post(
        "/auth/register",
        json={"tenant_name": tenant, "email": email, "password": password, "role": role},
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return {"Authorization": f"Bearer {data['access_token']}"}, data
