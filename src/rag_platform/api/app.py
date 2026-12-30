"""FastAPI application factory with lifespan management and consistent error handling."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from rag_platform.api.deps import AppContainer, build_container
from rag_platform.api.middleware import RequestContextMiddleware
from rag_platform.api.routes import auth, documents, health, query
from rag_platform.api.schemas import ErrorResponse
from rag_platform.config import Settings, get_settings
from rag_platform.core.exceptions import AppError
from rag_platform.observability.logging import configure_logging
from rag_platform.observability.tracing import init_observability


def create_app(
    settings: Settings | None = None,
    *,
    container: AppContainer | None = None,
) -> FastAPI:
    """Create and wire the FastAPI application.

    Accepting optional Settings and AppContainer makes integration tests completely
    isolated without relying on global singletons.
    """
    cfg = settings or get_settings()
    configure_logging(cfg.app_log_level)
    app_container = container or build_container(cfg)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.container = app_container
        yield
        # Graceful shutdown: release pooled database connections cleanly
        app_container.engine.dispose()

    app = FastAPI(
        title="Document Intelligence Platform",
        version="1.0.0",
        description=(
            "Production-oriented RAG API with PostgreSQL+pgvector, "
            "hybrid search, and citations."
        ),
        lifespan=lifespan,
    )
    app.state.container = app_container
    app.add_middleware(RequestContextMiddleware)

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        req_id = getattr(request.state, "request_id", "-")
        body = ErrorResponse(
            error_code=exc.error_code,
            message=exc.message,
            request_id=req_id,
            details=exc.details,
        )
        return JSONResponse(status_code=exc.status_code, content=body.model_dump())

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        req_id = getattr(request.state, "request_id", "-")
        body = ErrorResponse(
            error_code="internal_error",
            message="An unexpected internal error occurred.",
            request_id=req_id,
        )
        return JSONResponse(status_code=500, content=body.model_dump())

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(documents.router)
    app.include_router(query.router)

    init_observability(app, cfg)
    return app
