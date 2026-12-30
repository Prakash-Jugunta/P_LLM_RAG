"""HTTP middleware for request IDs, Prometheus metrics, structured access logs, and rate limits."""

import logging
import time
from collections import defaultdict, deque
from collections.abc import Callable
from uuid import uuid4

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from rag_platform.core.exceptions import RateLimitError
from rag_platform.observability.logging import request_id_var
from rag_platform.observability.metrics import HTTP_REQUEST_LATENCY_SECONDS, HTTP_REQUESTS_TOTAL

logger = logging.getLogger(__name__)


class SlidingWindowRateLimiter:
    """Simple, readable in-memory sliding-window rate limiter keyed by (bucket, subject).

    In multi-replica deployments, swap this for a Redis-backed limiter (documented in DECISIONS.md).
    """

    def __init__(self, window_seconds: int = 60) -> None:
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, limit: int) -> None:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        bucket = self._hits[key]
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= limit:
            raise RateLimitError(
                f"Rate limit exceeded ({limit} requests per {self.window_seconds}s)."
            )
        bucket.append(now)


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Attaches X-Request-ID, records latency/status metrics, and emits structured access logs."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        req_id = request.headers.get("X-Request-ID") or str(uuid4())
        token = request_id_var.set(req_id)
        request.state.request_id = req_id
        started = time.perf_counter()

        try:
            response = await call_next(request)
            status_code = response.status_code
        except Exception:
            status_code = 500
            raise
        finally:
            elapsed = time.perf_counter() - started
            HTTP_REQUESTS_TOTAL.labels(
                method=request.method, path=request.url.path, status=str(status_code)
            ).inc()
            HTTP_REQUEST_LATENCY_SECONDS.labels(
                method=request.method, path=request.url.path
            ).observe(elapsed)
            logger.info(
                "http_request method=%s path=%s status=%s duration_ms=%.1f",
                request.method,
                request.url.path,
                status_code,
                elapsed * 1000.0,
            )
            request_id_var.reset(token)

        response.headers["X-Request-ID"] = req_id
        return response
