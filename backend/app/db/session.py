"""Database engine and session factory.

The engine holds a pool of connections and is created once per process.
A session is a short unit of work: one per request, closed at the end.
"""

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


@lru_cache
def get_engine() -> Engine:
    settings = get_settings()
    return create_engine(
        settings.database_url,
        pool_pre_ping=True,  # test each pooled connection before use; survives DB restarts
        connect_args={"connect_timeout": 3},  # fail fast instead of hanging a request
    )


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """FastAPI dependency: open a session for the request and always close it."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


def database_is_reachable(session: Session) -> bool:
    """Run the cheapest possible query. Any database error means 'not reachable'."""
    try:
        session.execute(text("SELECT 1"))
    except Exception:
        return False
    return True
