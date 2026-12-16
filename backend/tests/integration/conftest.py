"""Fixtures for tests that need the full, migrated schema."""

from collections.abc import Iterator

import pytest
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from app.core.rate_limit import limiter
from app.db.session import get_db
from app.main import create_app
from tests.integration.helpers import (
    alembic_config,
    create_throwaway_database,
    drop_throwaway_database,
)

SCHEMA_TEST_DATABASE = "ooad_test_schema"


@pytest.fixture(scope="session")
def migrated_engine() -> Iterator[Engine]:
    """A throwaway database migrated to the latest revision, shared by the whole session."""
    url = create_throwaway_database(SCHEMA_TEST_DATABASE)
    command.upgrade(alembic_config(url), "head")
    engine = create_engine(url)
    yield engine
    engine.dispose()
    drop_throwaway_database(SCHEMA_TEST_DATABASE)


@pytest.fixture
def db(migrated_engine: Engine) -> Iterator[Session]:
    """A session whose work is always rolled back, so every test starts from the same state.

    join_transaction_mode="create_savepoint" lets a test call session.rollback() after an
    expected error without losing the outer transaction.
    """
    connection = migrated_engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    """The API with its database session replaced by the rolled-back test session."""
    app = create_app()

    def _session() -> Iterator[Session]:
        yield db

    app.dependency_overrides[get_db] = _session
    limiter.reset()
    limiter.enabled = True
    # https: the session cookie is Secure, so the test client sends it only over HTTPS
    with TestClient(app, base_url="https://testserver") as test_client:
        yield test_client
    limiter.reset()
