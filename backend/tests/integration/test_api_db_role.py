"""The API's database role (ooad_api, migration 0004) can do what the API needs and nothing else.

Each statement runs in its own transaction under SET LOCAL ROLE ooad_api, then rolls back.
42501 is PostgreSQL's code for "insufficient privilege".
"""

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.reference_queries import KPI_SQL_DIR
from app.modules.auth import service, user_service
from app.modules.auth.user_schemas import UserUpdate

pytestmark = pytest.mark.integration

DENIED = "42501"


def _as_api_role(engine: Engine, statement: str) -> str | None:
    """None if the statement ran, else the PostgreSQL error code."""
    with engine.connect() as connection:
        transaction = connection.begin()
        try:
            connection.execute(text("SET LOCAL ROLE ooad_api"))
            connection.execute(text(statement))
            return None
        except DBAPIError as error:
            return error.orig.sqlstate
        finally:
            transaction.rollback()


@pytest.mark.parametrize(
    "statement",
    [
        "SELECT count(*) FROM vessels",
        "SELECT count(*) FROM equipment_readings",
        "SELECT count(*) FROM operational_costs",
        "SELECT count(*) FROM etl_runs",
        "INSERT INTO audit_logs (action) VALUES ('LOGIN')",
        "UPDATE users SET failed_login_count = 0 WHERE false",
        "UPDATE vessels SET status = status WHERE false",
        "UPDATE maintenance_orders SET status = status WHERE false",
    ],
)
def test_api_role_can_read_and_make_the_mvp_writes(migrated_engine, statement) -> None:
    assert _as_api_role(migrated_engine, statement) is None


@pytest.mark.parametrize(
    "statement",
    [
        "DELETE FROM vessels",
        "DELETE FROM users",
        "TRUNCATE fuel_records",
        "UPDATE fuel_records SET operating_hours = 1 WHERE false",
        "UPDATE etl_runs SET status = 'failed' WHERE false",
        "INSERT INTO users (email, full_name, password_hash, role_id) VALUES ('x@x', 'x', 'x', 1)",
        "UPDATE role_permissions SET role_id = role_id WHERE false",
        "CREATE TABLE intruder (id int)",
        "DROP TABLE vessels",
        "ALTER TABLE vessels ADD COLUMN x int",
    ],
)
def test_api_role_cannot_delete_or_change_the_schema(migrated_engine, statement) -> None:
    assert _as_api_role(migrated_engine, statement) == DENIED


@pytest.mark.parametrize("path", sorted(KPI_SQL_DIR.glob("*.sql")), ids=lambda path: path.stem)
def test_api_role_can_run_every_kpi_reference_query(migrated_engine, path) -> None:
    """The dashboard, maintenance, fuel and cost endpoints run these files as ooad_api."""
    params = {
        "period_start": "2026-01-01",
        "period_end": "2026-02-01",
        "vessel_code": None,
        "as_of": "2026-02-01",
    }
    with migrated_engine.connect() as connection:
        transaction = connection.begin()
        try:
            connection.execute(text("SET LOCAL ROLE ooad_api"))
            connection.execute(text(path.read_text(encoding="utf-8")), params).all()
        finally:
            transaction.rollback()


def test_api_role_cannot_give_itself_more_rights(migrated_engine) -> None:
    assert _as_api_role(migrated_engine, "ALTER ROLE ooad_api SUPERUSER") == DENIED


def test_sign_in_and_user_admin_work_under_the_api_role(db: Session) -> None:
    """The real services, run with the API role's rights only."""
    admin = service.create_user(
        db, "boss@example.com", "Boss", "correct horse battery", "Administrator"
    )
    other = service.create_user(
        db, "worker@example.com", "Worker", "correct horse battery", "Viewer"
    )
    db.commit()  # users are created by the owner role (admin command), not by the API
    db.execute(text("SET LOCAL ROLE ooad_api"))
    client = service.ClientInfo(ip_address="10.0.0.1", user_agent="pytest")
    result = service.login(db, "boss@example.com", "correct horse battery", client, get_settings())
    assert result.user.role == "Administrator"
    with pytest.raises(service.AuthenticationError):
        service.login(db, "boss@example.com", "wrong password here", client, get_settings())
    updated = user_service.update_user(db, admin, other.id, UserUpdate(role="Data Analyst"), client)
    assert updated.role == "Data Analyst"
