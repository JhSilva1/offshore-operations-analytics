"""Database fixtures for the ETL load tests.

The tests use a throwaway database, ooad_test_etl, created next to the development database
and dropped at the end. The development database is never changed. Migrations come from the
backend (uv run alembic upgrade head in backend/), so the schema is the real one.
"""

import os
import shutil
import subprocess
from collections.abc import Iterator

import psycopg
import pytest
from psycopg import sql

from ooad_pipelines.etl import EtlOutcome, run_etl
from ooad_pipelines.settings import REPO_ROOT, DatabaseSettings

TEST_DB = "ooad_test_etl"


def _admin_connection(settings: DatabaseSettings) -> psycopg.Connection:
    return psycopg.connect(**settings.connect_kwargs(), autocommit=True)


@pytest.fixture(scope="session")
def etl_settings() -> Iterator[DatabaseSettings]:
    try:
        settings = DatabaseSettings()
        _admin_connection(settings).close()
    except Exception as error:  # no .env, or PostgreSQL not running
        if os.environ.get("REQUIRE_DATABASE") == "1":
            raise
        pytest.skip(f"PostgreSQL not reachable: {type(error).__name__}")

    drop = sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(TEST_DB))
    with _admin_connection(settings) as connection:
        connection.execute(drop)
        connection.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(TEST_DB)))
    uv = shutil.which("uv")
    assert uv, "uv not found on PATH"
    migrate = subprocess.run(  # noqa: S603 - fixed command, no user input
        [uv, "run", "alembic", "upgrade", "head"],
        cwd=REPO_ROOT / "backend",
        env={**os.environ, "POSTGRES_DB": TEST_DB},
        capture_output=True,
        text=True,
        check=False,
    )
    assert migrate.returncode == 0, migrate.stderr[-2000:]
    try:
        yield DatabaseSettings(postgres_db=TEST_DB)
    finally:
        with _admin_connection(settings) as connection:
            connection.execute(drop)


@pytest.fixture(scope="session")
def loaded(etl_settings, generated_dir, tmp_path_factory) -> EtlOutcome:
    """The ETL run once on the default generated files (with planted problems)."""
    return run_etl(generated_dir, tmp_path_factory.mktemp("processed"), settings=etl_settings)
