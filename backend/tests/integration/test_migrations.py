"""Integration tests for the migration history itself.

They run against their own throwaway database (ooad_test_migrations), because they
downgrade the schema all the way to empty.
"""

from collections.abc import Iterator

import pytest
from alembic import command
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

from tests.integration.helpers import (
    alembic_config,
    create_throwaway_database,
    drop_throwaway_database,
)

pytestmark = pytest.mark.integration

TEST_DATABASE = "ooad_test_migrations"


@pytest.fixture(scope="module")
def test_database_url() -> Iterator[URL]:
    url = create_throwaway_database(TEST_DATABASE)
    yield url
    drop_throwaway_database(TEST_DATABASE)


def _state(url: URL) -> dict[str, object]:
    engine = create_engine(url)
    with engine.connect() as connection:
        state = {
            "btree_gist": connection.execute(
                text("SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'btree_gist')")
            ).scalar_one(),
            "analytics_schema": connection.execute(
                text(
                    "SELECT EXISTS (SELECT 1 FROM information_schema.schemata "
                    "WHERE schema_name = 'analytics')"
                )
            ).scalar_one(),
            "analytics_views": connection.execute(
                text(
                    "SELECT count(*) FROM information_schema.views WHERE table_schema = 'analytics'"
                )
            ).scalar_one(),
            "public_tables": connection.execute(
                text(
                    "SELECT count(*) FROM information_schema.tables "
                    "WHERE table_schema = 'public' AND table_name <> 'alembic_version'"
                )
            ).scalar_one(),
        }
    engine.dispose()
    return state


def test_upgrade_to_head_creates_everything(test_database_url):
    command.upgrade(alembic_config(test_database_url), "head")

    assert _state(test_database_url) == {
        "btree_gist": True,
        "analytics_schema": True,
        "analytics_views": 12,
        "public_tables": 23,
    }


def test_downgrade_to_base_and_back_is_clean(test_database_url):
    config = alembic_config(test_database_url)

    command.downgrade(config, "base")
    assert _state(test_database_url) == {
        "btree_gist": False,
        "analytics_schema": False,
        "analytics_views": 0,
        "public_tables": 0,
    }

    command.upgrade(config, "head")
    assert _state(test_database_url)["public_tables"] == 23
    assert _state(test_database_url)["analytics_views"] == 12
