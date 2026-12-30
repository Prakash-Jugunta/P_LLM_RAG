"""MCP server bridging IDE agents (Cursor, Claude Desktop, Windsurf) to the RAG API.

Calls the authenticated FastAPI endpoints rather than bypassing authorization,
so MCP tool invocations inherit the exact same tenant/ACL isolation as REST calls.
"""

import os
from typing import Any

import httpx

API_BASE_URL = os.getenv("RAG_API_URL", "http://localhost:8000").rstrip("/")
API_TOKEN = os.getenv("RAG_API_TOKEN", "")


def _headers() -> dict[str, str]:
    if not API_TOKEN:
        raise RuntimeError("Set RAG_API_TOKEN to a valid Bearer JWT before calling MCP tools.")
    return {"Authorization": f"Bearer {API_TOKEN}"}


def search_documents(
    query: str, top_k: int = 5, retrieval_mode: str = "hybrid"
) -> list[dict[str, Any]]:
    """Retrieve the top-k relevant document passages for a query."""
    resp = httpx.post(
        f"{API_BASE_URL}/query",
        headers=_headers(),
        json={"question": query, "top_k": top_k, "retrieval_mode": retrieval_mode},
        timeout=30.0,
    )
    resp.raise_for_status()
    return resp.json().get("passages", [])


def ask_documents(question: str, top_k: int = 5, retrieval_mode: str = "hybrid") -> dict[str, Any]:
    """Ask a natural-language question and receive a grounded answer with citations."""
    resp = httpx.post(
        f"{API_BASE_URL}/query",
        headers=_headers(),
        json={"question": question, "top_k": top_k, "retrieval_mode": retrieval_mode},
        timeout=30.0,
    )
    resp.raise_for_status()
    data = resp.json()
    return {
        "answer": data["answer"],
        "citations": data["citations"],
        "abstained": data["abstained"],
        "reason": data["reason"],
    }


def main() -> None:
    """Start the FastMCP stdio server (requires optional 'mcp' dependency)."""
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError as exc:
        raise SystemExit("Install the MCP extra first: pip install -e '.[mcp]'") from exc

    mcp = FastMCP("document-intelligence-platform")
    mcp.tool()(search_documents)
    mcp.tool()(ask_documents)
    mcp.run()


if __name__ == "__main__":
    main()
