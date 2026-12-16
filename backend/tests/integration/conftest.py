"""Fixtures for tests that need the full, migrated schema."""

from collections.abc import Iterator

import pytest
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from app.core.rate_limit import limiter
from app.db.session import CONNECT_ARGS, get_db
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
    engine = create_engine(url, connect_args=CONNECT_ARGS)  # same session settings as the app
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


DEMO_PASSWORD = "demo password 2026"


@pytest.fixture
def demo_users(db: Session) -> None:
    """The five demo accounts (one per role), inside the rolled-back test transaction."""
    from app.cli import create_demo_users

    create_demo_users(db, DEMO_PASSWORD)


def auth_headers(client: TestClient, role: str) -> dict[str, str]:
    """Bearer header of the demo account of `role` (cookies cleared, so only the header counts)."""
    from app.cli import DEMO_USERS

    email = {r: e for e, _, r in DEMO_USERS}[role]
    response = client.post(
        "/api/v1/auth/token", data={"username": email, "password": DEMO_PASSWORD}
    )
    assert response.status_code == 200, response.text
    client.cookies.clear()
    return {"Authorization": f"Bearer {response.json()['access_token']}"}
