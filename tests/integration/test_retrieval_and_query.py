"""Integration tests for retrieval modes, metadata filters, abstention, and observability."""

from pathlib import Path

from fastapi.testclient import TestClient
from tests.conftest import register_and_headers


def test_retrieval_modes_abstention_and_health_endpoints(client: TestClient) -> None:
    assert client.get("/health").status_code == 200
    assert client.get("/ready").status_code == 200

    headers, _ = register_and_headers(client, tenant="ml-team", email="ml@team.com")
    for pdf in sorted(Path("sample_data").glob("*.pdf")):
        resp = client.post(
            "/documents",
            headers=headers,
            files={"file": (pdf.name, pdf.read_bytes(), "application/pdf")},
        )
        assert resp.status_code == 201

    # Hybrid query with filename filter finds overfitting on page 3
    q_resp = client.post(
        "/query",
        headers=headers,
        json={
            "question": "What is overfitting and how can regularization reduce it?",
            "retrieval_mode": "hybrid",
            "filename": "01_machine_learning_basics.pdf",
            "top_k": 3,
        },
    )
    assert q_resp.status_code == 200
    data = q_resp.json()
    assert data["abstained"] is False
    assert len(data["citations"]) >= 1
    assert any(c["page"] == 3 for c in data["citations"])
    assert "X-Request-ID" in q_resp.headers

    # Unanswerable query abstains cleanly
    unans = client.post(
        "/query",
        headers=headers,
        json={"question": "What is the capital of Mars in 2099?", "retrieval_mode": "hybrid"},
    )
    assert unans.status_code == 200
    assert unans.json()["abstained"] is True
    assert unans.json()["citations"] == []

    # Prometheus /metrics endpoint exposes custom counters
    metrics_resp = client.get("/metrics")
    assert metrics_resp.status_code == 200
    assert "rag_http_requests_total" in metrics_resp.text
    assert "rag_query_latency_seconds" in metrics_resp.text
