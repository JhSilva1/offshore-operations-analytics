"""The read-only role for Power BI (ooad_readonly, migration 0006) reads the star schema only.

Each statement runs in its own transaction under SET LOCAL ROLE ooad_readonly, then rolls
back. 42501 is PostgreSQL's code for "insufficient privilege".
"""

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.exc import DBAPIError

pytestmark = pytest.mark.integration

DENIED = "42501"
STAR_VIEWS = [
    "dim_date",
    "dim_vessel",
    "dim_equipment",
    "dim_cost_category",
    "fact_vessel_day",
    "fact_fuel",
    "fact_cost",
    "fact_maintenance_order",
    "fact_equipment_run",
    "fact_mission",
    "fact_hse_event",
    "fact_hse_hours",
]


def _as_readonly_role(engine: Engine, statement: str) -> str | None:
    """None if the statement ran, else the PostgreSQL error code."""
    with engine.connect() as connection:
        transaction = connection.begin()
        try:
            connection.execute(text("SET LOCAL ROLE ooad_readonly"))
            result = connection.execute(text(statement))
            if result.returns_rows:
                result.all()
            return None
        except DBAPIError as error:
            return error.orig.sqlstate
        finally:
            transaction.rollback()


def test_the_analytics_schema_holds_exactly_the_star_views(migrated_engine) -> None:
    with migrated_engine.connect() as connection:
        views = connection.execute(
            text(
                "SELECT table_name FROM information_schema.views "
                "WHERE table_schema = 'analytics' ORDER BY table_name"
            )
        ).scalars()
        assert sorted(views) == sorted(STAR_VIEWS)


@pytest.mark.parametrize(
    "statement",
    [f"SELECT * FROM analytics.{view} LIMIT 5" for view in STAR_VIEWS],  # noqa: S608 - fixed names
)
def test_readonly_role_can_read_every_star_view(migrated_engine, statement) -> None:
    assert _as_readonly_role(migrated_engine, statement) is None


@pytest.mark.parametrize(
    "statement",
    [
        "SELECT * FROM vessels",
        "SELECT * FROM users",
        "SELECT * FROM audit_logs",
        "SELECT * FROM operational_costs",
        "SELECT * FROM etl_runs",
        "UPDATE vessels SET status = status WHERE false",
        "DELETE FROM fuel_records",
        "INSERT INTO audit_logs (action) VALUES ('LOGIN')",
        "CREATE TABLE analytics.intruder (id int)",
        "CREATE TABLE public.intruder (id int)",
        "CREATE VIEW analytics.intruder AS SELECT 1",
        "DROP VIEW analytics.fact_cost",
        "ALTER ROLE ooad_readonly SUPERUSER",
    ],
)
def test_readonly_role_cannot_touch_tables_or_change_anything(migrated_engine, statement) -> None:
    assert _as_readonly_role(migrated_engine, statement) == DENIED
