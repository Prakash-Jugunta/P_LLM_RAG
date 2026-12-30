"""Prometheus metrics exposed at GET /metrics."""

from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

HTTP_REQUESTS_TOTAL = Counter(
    "rag_http_requests_total",
    "Total HTTP requests handled by the API",
    ["method", "path", "status"],
)
HTTP_REQUEST_LATENCY_SECONDS = Histogram(
    "rag_http_request_latency_seconds",
    "HTTP request latency in seconds",
    ["method", "path"],
)
QUERY_LATENCY_SECONDS = Histogram(
    "rag_query_latency_seconds",
    "End-to-end RAG query latency in seconds",
    ["retrieval_mode"],
)
LLM_TOKENS_TOTAL = Counter(
    "rag_llm_tokens_total",
    "Total LLM tokens consumed",
    ["model", "token_type"],
)
LLM_COST_USD_TOTAL = Counter(
    "rag_llm_cost_usd_total",
    "Estimated LLM spend in USD",
    ["model"],
)
INGESTION_JOBS_TOTAL = Counter(
    "rag_ingestion_jobs_total",
    "Document ingestion job outcomes",
    ["status"],
)


def render_metrics() -> tuple[bytes, str]:
    """Return Prometheus exposition bytes and Content-Type header."""
    return generate_latest(), CONTENT_TYPE_LATEST
