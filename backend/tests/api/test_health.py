"""API tests for /api/v1/health.

The database dependency is replaced with fakes, so these tests run without PostgreSQL.
"""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.db.session import get_db
from app.main import create_app


class _HealthySession:
    def execute(self, *_args, **_kwargs):
        return None


class _BrokenSession:
    def execute(self, *_args, **_kwargs):
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))


def _client_with(session) -> TestClient:
    app = create_app()

    def _override() -> Iterator[object]:
        yield session

    app.dependency_overrides[get_db] = _override
    return TestClient(app)


def test_health_returns_200_when_database_answers():
    response = _client_with(_HealthySession()).get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_health_returns_503_when_database_is_down():
    response = _client_with(_BrokenSession()).get("/api/v1/health")

    assert response.status_code == 503
    assert response.json() == {"status": "degraded", "database": "unavailable"}


@pytest.mark.parametrize("path", ["/docs", "/openapi.json"])
def test_api_documentation_is_published(path):
    response = _client_with(_HealthySession()).get(path)

    assert response.status_code == 200
