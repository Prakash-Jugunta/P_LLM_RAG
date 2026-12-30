"""Integration tests proving strict cross-tenant and document-level ACL isolation."""

from fastapi.testclient import TestClient
from tests.conftest import register_and_headers


def test_cross_tenant_isolation_on_documents_and_queries(client: TestClient) -> None:
    headers_a, _ = register_and_headers(client, tenant="tenant-alpha", email="alice@alpha.com")
    headers_b, _ = register_and_headers(client, tenant="tenant-beta", email="bob@beta.com")

    # Alice uploads a secret document in tenant-alpha
    upload = client.post(
        "/documents",
        headers=headers_a,
        files={
            "file": ("alpha_secret.txt", b"Project Orion launch code is ZEPHYR-99.", "text/plain")
        },
        data={"visibility": "tenant"},
    )
    assert upload.status_code == 201
    doc_id = upload.json()["id"]

    # Bob in tenant-beta cannot list, get, delete, or retrieve Alpha's document
    assert client.get("/documents", headers=headers_b).json()["total"] == 0
    assert client.get(f"/documents/{doc_id}", headers=headers_b).status_code == 403
    assert client.delete(f"/documents/{doc_id}", headers=headers_b).status_code == 403

    query_b = client.post(
        "/query",
        headers=headers_b,
        json={"question": "What is the Project Orion launch code?", "retrieval_mode": "hybrid"},
    )
    assert query_b.status_code == 200
    assert query_b.json()["passages"] == []
    assert query_b.json()["abstained"] is True

    # Alice can retrieve and get a cited answer
    query_a = client.post(
        "/query",
        headers=headers_a,
        json={"question": "What is the Project Orion launch code?", "retrieval_mode": "hybrid"},
    )
    assert query_a.status_code == 200
    assert query_a.json()["abstained"] is False
    assert "ZEPHYR-99" in query_a.json()["answer"]


def test_private_vs_tenant_visibility_within_same_tenant(client: TestClient) -> None:
    headers_owner, _ = register_and_headers(client, tenant="acme", email="owner@acme.com")
    headers_peer, _ = register_and_headers(client, tenant="acme", email="peer@acme.com")

    resp = client.post(
        "/documents",
        headers=headers_owner,
        files={"file": ("private_notes.txt", b"Private salary memo: 500k.", "text/plain")},
        data={"visibility": "private"},
    )
    assert resp.status_code == 201
    doc_id = resp.json()["id"]

    # Peer in the same tenant cannot read or query a private document
    assert client.get(f"/documents/{doc_id}", headers=headers_peer).status_code == 403
    peer_query = client.post(
        "/query",
        headers=headers_peer,
        json={"question": "What is in the private salary memo?"},
    )
    assert peer_query.json()["passages"] == []
    assert peer_query.json()["abstained"] is True
