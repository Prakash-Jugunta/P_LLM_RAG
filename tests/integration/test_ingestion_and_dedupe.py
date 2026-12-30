"""Integration tests for PDF ingestion, job status tracking, deduplication, and re-indexing."""

from pathlib import Path

from fastapi.testclient import TestClient
from tests.conftest import register_and_headers

SAMPLE_PDF = Path("sample_data/02_rag_and_embeddings.pdf")


def test_upload_dedupe_status_and_reindex(client: TestClient) -> None:
    headers, _ = register_and_headers(client, tenant="org1", email="dev@org1.com")
    pdf_bytes = SAMPLE_PDF.read_bytes()

    first = client.post(
        "/documents",
        headers=headers,
        files={"file": (SAMPLE_PDF.name, pdf_bytes, "application/pdf")},
    )
    assert first.status_code == 201
    body = first.json()
    assert body["status"] == "indexed"
    assert body["page_count"] == 3
    assert body["chunk_count"] >= 3
    assert body["deduplicated"] is False
    doc_id = body["id"]

    # Ingestion job status is recorded with duration
    status_resp = client.get(f"/documents/{doc_id}/status", headers=headers)
    assert status_resp.status_code == 200
    assert status_resp.json()["status"] == "completed"
    assert status_resp.json()["duration_ms"] >= 0

    # Uploading the exact same bytes again deduplicates instead of creating a second row
    second = client.post(
        "/documents",
        headers=headers,
        files={"file": ("copy_of_rag.pdf", pdf_bytes, "application/pdf")},
    )
    assert second.status_code == 201
    assert second.json()["id"] == doc_id
    assert second.json()["deduplicated"] is True

    # Explicit re-index succeeds and replaces chunks cleanly
    reindex = client.post(f"/documents/{doc_id}/reindex", headers=headers)
    assert reindex.status_code == 202
    assert reindex.json()["status"] == "completed"
