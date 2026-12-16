"""Integration test against the real PostgreSQL started by Docker Compose.

Skipped automatically when the database is not reachable, so `pytest` still
passes on a machine where Docker is not running.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.db.session import get_engine
from app.main import create_app
from tests.integration.helpers import database_unavailable

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def engine():
    engine = get_engine()
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except OperationalError:
        database_unavailable("PostgreSQL is not reachable; start it with `docker compose up -d db`")
    return engine


def test_server_is_postgresql_18_or_newer(engine):
    with engine.connect() as connection:
        version_num = connection.execute(text("SHOW server_version_num")).scalar_one()

    assert int(version_num) >= 180000


def test_health_endpoint_reports_database_ok(engine):
    response = TestClient(create_app()).get("/api/v1/health")

    assert response.status_code == 200
    assert response.json()["database"] == "ok"
