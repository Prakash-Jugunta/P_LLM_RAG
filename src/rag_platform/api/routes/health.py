"""Liveness (/health), readiness (/ready), and Prometheus metrics (/metrics) endpoints."""

from fastapi import APIRouter, Depends, Response

from rag_platform.api.deps import AppContainer, get_container
from rag_platform.db.session import check_db_health
from rag_platform.observability.metrics import render_metrics

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict[str, str]:
    """Liveness probe — confirms the API process is running."""
    return {"status": "ok"}


@router.get("/ready")
def ready(container: AppContainer = Depends(get_container)) -> Response:
    """Readiness probe — confirms PostgreSQL connectivity before receiving traffic."""
    if not check_db_health(container.engine):
        return Response(
            content='{"status":"not_ready"}', media_type="application/json", status_code=503
        )
    return Response(content='{"status":"ready"}', media_type="application/json", status_code=200)


@router.get("/metrics")
def metrics() -> Response:
    """Prometheus scrape endpoint."""
    body, content_type = render_metrics()
    return Response(content=body, media_type=content_type)
