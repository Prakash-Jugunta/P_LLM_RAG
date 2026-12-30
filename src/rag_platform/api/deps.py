"""Dependency injection container and FastAPI Depends helpers.

Wiring all services in one explicit AppContainer makes dependencies obvious
when reading the codebase and trivial to override in tests.
"""

from collections.abc import Generator
from dataclasses import dataclass

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from rag_platform.api.middleware import SlidingWindowRateLimiter
from rag_platform.auth.security import decode_access_token
from rag_platform.chunking.chunker import RecursiveChunker
from rag_platform.config import Settings
from rag_platform.core.exceptions import AuthenticationError
from rag_platform.core.interfaces import EmbeddingProvider, FileStorage, LLMProvider, Reranker
from rag_platform.db.models import User
from rag_platform.db.session import create_db_engine, create_session_factory, session_scope
from rag_platform.document_loader.loader import DocumentLoader
from rag_platform.embeddings.factory import create_embedding_provider
from rag_platform.generator.factory import create_llm_provider
from rag_platform.generator.service import GenerationService
from rag_platform.ingestion.dispatcher import IngestionDispatcher
from rag_platform.ingestion.pipeline import IngestionPipeline
from rag_platform.retriever.reranker import CrossEncoderReranker, NoOpReranker
from rag_platform.retriever.retriever import Retriever
from rag_platform.storage.factory import create_file_storage
from rag_platform.vector_store.pgvector_store import PgVectorStore

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class AppContainer:
    """Holds all long-lived application services created at startup."""

    settings: Settings
    engine: Engine
    session_factory: sessionmaker[Session]
    file_storage: FileStorage
    embedding_provider: EmbeddingProvider
    llm_provider: LLMProvider
    vector_store: PgVectorStore
    retriever: Retriever
    generation_service: GenerationService
    ingestion_pipeline: IngestionPipeline
    ingestion_dispatcher: IngestionDispatcher
    rate_limiter: SlidingWindowRateLimiter


def build_container(
    settings: Settings,
    *,
    embedding_provider: EmbeddingProvider | None = None,
    llm_provider: LLMProvider | None = None,
    reranker: Reranker | None = None,
    file_storage: FileStorage | None = None,
) -> AppContainer:
    """Construct the dependency graph from Settings with optional test overrides."""
    engine = create_db_engine(settings.database_url)
    session_factory = create_session_factory(engine)
    storage = file_storage or create_file_storage(settings)
    embedder = embedding_provider or create_embedding_provider(settings)
    llm = llm_provider or create_llm_provider(settings)
    if reranker is None:
        reranker = (
            CrossEncoderReranker(settings.reranker_model)
            if settings.enable_reranker
            else NoOpReranker()
        )

    vector_store = PgVectorStore()
    retriever = Retriever(
        embedding_provider=embedder,
        vector_store=vector_store,
        reranker=reranker,
        rrf_k=settings.rrf_k,
        similarity_threshold=settings.similarity_threshold,
    )
    generation_service = GenerationService(llm, max_context_chars=settings.llm_max_context_chars)
    pipeline = IngestionPipeline(
        file_storage=storage,
        loader=DocumentLoader(),
        chunker=RecursiveChunker(
            chunk_size=settings.chunk_size, chunk_overlap=settings.chunk_overlap
        ),
        embedding_provider=embedder,
        vector_store=vector_store,
        batch_size=settings.embedding_batch_size,
    )
    dispatcher = IngestionDispatcher(pipeline=pipeline, redis_url=settings.redis_url)

    return AppContainer(
        settings=settings,
        engine=engine,
        session_factory=session_factory,
        file_storage=storage,
        embedding_provider=embedder,
        llm_provider=llm,
        vector_store=vector_store,
        retriever=retriever,
        generation_service=generation_service,
        ingestion_pipeline=pipeline,
        ingestion_dispatcher=dispatcher,
        rate_limiter=SlidingWindowRateLimiter(),
    )


def get_container(request: Request) -> AppContainer:
    return request.app.state.container


def get_db(container: AppContainer = Depends(get_container)) -> Generator[Session, None, None]:
    yield from session_scope(container.session_factory)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    container: AppContainer = Depends(get_container),
    db: Session = Depends(get_db),
) -> User:
    """Authenticate the Bearer JWT and return the active User row."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthenticationError("Missing Bearer access token.")

    payload = decode_access_token(
        credentials.credentials,
        secret_key=container.settings.jwt_secret_key,
        algorithm=container.settings.jwt_algorithm,
    )
    user_id = payload.get("sub")
    user = db.get(User, user_id) if user_id else None
    if user is None or not user.is_active:
        raise AuthenticationError("Authenticated user no longer exists or is inactive.")
    return user
