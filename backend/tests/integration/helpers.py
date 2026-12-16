"""Shared helpers for integration tests.

Locally, integration tests are skipped when PostgreSQL is not running.
In CI the database must be there, so the workflow sets REQUIRE_DATABASE=1 and a missing
database becomes a test failure instead of a silent skip.

Tests never touch the development database `ooad`: each test module that changes the
schema or data works on its own throwaway database created next to it.
"""

import os
from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import OperationalError

from app.core.config import get_settings

BACKEND_DIR = Path(__file__).resolve().parents[2]


def database_unavailable(reason: str) -> None:
    if os.environ.get("REQUIRE_DATABASE") == "1":
        pytest.fail(f"{reason} (REQUIRE_DATABASE=1, so this is an error in CI)")
    pytest.skip(reason)


def create_throwaway_database(name: str) -> URL:
    """(Re)create an empty database next to the development one and return its URL."""
    dev_url = get_settings().database_url
    admin_engine = create_engine(dev_url, isolation_level="AUTOCOMMIT")
    try:
        with admin_engine.connect() as connection:
            connection.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
            connection.execute(text(f'CREATE DATABASE "{name}"'))
    except OperationalError:
        database_unavailable("PostgreSQL is not reachable; start it with `docker compose up -d db`")
    finally:
        admin_engine.dispose()
    return dev_url.set(database=name)


def drop_throwaway_database(name: str) -> None:
    admin_engine = create_engine(get_settings().database_url, isolation_level="AUTOCOMMIT")
    with admin_engine.connect() as connection:
        connection.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
    admin_engine.dispose()


def alembic_config(url: URL) -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.attributes["connection_url"] = url
    config.attributes["configure_logger"] = False
    return config
