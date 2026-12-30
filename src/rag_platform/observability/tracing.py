"""Optional OpenTelemetry and Opik tracing integration.

Both tracers are strictly opt-in so the platform runs cleanly without external
collectors in local development and CI.
"""

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from rag_platform.config import Settings

logger = logging.getLogger(__name__)


def init_observability(app: Any, settings: Settings) -> None:
    """Attach optional OpenTelemetry FastAPI instrumentation when enabled."""
    if settings.enable_otel:
        try:
            from opentelemetry import trace
            from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
            from opentelemetry.sdk.resources import Resource
            from opentelemetry.sdk.trace import TracerProvider

            provider = TracerProvider(
                resource=Resource.create({"service.name": settings.otel_service_name})
            )
            trace.set_tracer_provider(provider)
            FastAPIInstrumentor.instrument_app(app)
            logger.info("OpenTelemetry instrumentation enabled.")
        except ImportError:
            logger.warning("ENABLE_OTEL=true but opentelemetry packages are not installed.")

    if settings.enable_opik:
        try:
            import opik

            opik.configure(use_local=False)
            logger.info("Opik tracing enabled for project=%s", settings.opik_project_name)
        except Exception as exc:
            logger.warning("ENABLE_OPIK=true but Opik failed to initialize: %s", exc)


@contextmanager
def trace_span(name: str, attributes: dict[str, Any] | None = None) -> Iterator[None]:
    """Lightweight span wrapper that no-ops cleanly when OTel is not installed."""
    try:
        from opentelemetry import trace

        tracer = trace.get_tracer("rag_platform")
        with tracer.start_as_current_span(name) as span:
            if attributes:
                for key, value in attributes.items():
                    span.set_attribute(key, str(value))
            yield
    except ImportError:
        yield
