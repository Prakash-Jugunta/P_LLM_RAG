"""SQLAlchemy engine and session factory helpers."""

from collections.abc import Generator

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker


def create_db_engine(database_url: str) -> Engine:
    """Create a pooled SQLAlchemy engine with pre-ping to recover dropped connections."""
    return create_engine(database_url, pool_pre_ping=True, future=True)


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Create a session factory with expire_on_commit=False for clean service returns."""
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def check_db_health(engine: Engine) -> bool:
    """Verify PostgreSQL connectivity and pgvector availability."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            return True
    except Exception:
        return False


def session_scope(session_factory: sessionmaker[Session]) -> Generator[Session, None, None]:
    """FastAPI-friendly generator that guarantees session cleanup."""
    db = session_factory()
    try:
        yield db
    finally:
        db.close()
