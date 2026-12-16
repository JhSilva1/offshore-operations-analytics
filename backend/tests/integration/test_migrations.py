"""Integration tests for Alembic migrations.

They run against a throwaway database (ooad_test) created next to the development
database, never against the development database itself, because they downgrade
the schema all the way to empty.
"""

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import OperationalError

from app.core.config import get_settings
from tests.integration.helpers import database_unavailable

pytestmark = pytest.mark.integration

BACKEND_DIR = Path(__file__).resolve().parents[2]
TEST_DATABASE = "ooad_test"


@pytest.fixture(scope="module")
def test_database_url() -> URL:
    """Create an empty ooad_test database, hand its URL to the tests, then drop it."""
    dev_url = get_settings().database_url
    admin_engine = create_engine(dev_url, isolation_level="AUTOCOMMIT")
    try:
        with admin_engine.connect() as connection:
            connection.execute(text(f'DROP DATABASE IF EXISTS "{TEST_DATABASE}" WITH (FORCE)'))
            connection.execute(text(f'CREATE DATABASE "{TEST_DATABASE}"'))
    except OperationalError:
        admin_engine.dispose()
        database_unavailable("PostgreSQL is not reachable; start it with `docker compose up -d db`")

    yield dev_url.set(database=TEST_DATABASE)

    with admin_engine.connect() as connection:
        connection.execute(text(f'DROP DATABASE IF EXISTS "{TEST_DATABASE}" WITH (FORCE)'))
    admin_engine.dispose()


def _alembic_config(url: URL) -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.attributes["connection_url"] = url
    config.attributes["configure_logger"] = False
    return config


def _foundation_state(url: URL) -> dict[str, bool]:
    engine = create_engine(url)
    with engine.connect() as connection:
        has_extension = connection.execute(
            text("SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'btree_gist')")
        ).scalar_one()
        has_schema = connection.execute(
            text(
                "SELECT EXISTS (SELECT 1 FROM information_schema.schemata "
                "WHERE schema_name = 'analytics')"
            )
        ).scalar_one()
    engine.dispose()
    return {"btree_gist": has_extension, "analytics_schema": has_schema}


def test_upgrade_to_head_creates_foundation(test_database_url):
    command.upgrade(_alembic_config(test_database_url), "head")

    assert _foundation_state(test_database_url) == {"btree_gist": True, "analytics_schema": True}


def test_downgrade_to_base_and_back_is_clean(test_database_url):
    config = _alembic_config(test_database_url)

    command.downgrade(config, "base")
    assert _foundation_state(test_database_url) == {"btree_gist": False, "analytics_schema": False}

    command.upgrade(config, "head")
    assert _foundation_state(test_database_url) == {"btree_gist": True, "analytics_schema": True}
