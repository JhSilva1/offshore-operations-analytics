"""The star schema views (analytics.dim_* and analytics.fact_*, migrations 0006 and 0011) on
the loaded database: every row is there, and each dashboard KPI added up from the views equals its
reference query in analytics/sql/kpi/.

The view queries below are what the Power BI measures do (docs/bi.md): sum or count over a
fact, filtered by whole UTC days and, optionally, one vessel. They run as ooad_readonly, the
role Power BI uses, and in time zones other than UTC, because Power BI does not set one.
"""

from datetime import date
from decimal import Decimal

import psycopg
import pytest

from ooad_pipelines.kpi import KPI_SQL, run_query

pytestmark = pytest.mark.integration

SCENARIOS = [
    pytest.param(date(2025, 12, 1), date(2026, 12, 1), None, id="year-fleet"),
    pytest.param(date(2026, 3, 1), date(2026, 4, 1), None, id="march-fleet"),
    pytest.param(date(2025, 12, 1), date(2026, 12, 1), "SIM-PSV-02", id="year-one-vessel"),
    pytest.param(date(2026, 6, 1), date(2026, 9, 1), "SIM-AHTS-01", id="quarter-one-vessel"),
]
TIME_ZONES = ["America/Sao_Paulo", "Asia/Tokyo"]

# Every query ends with the same vessel filter: %(v)s is a vessel code, or NULL for the fleet.
STAR_KPI = {
    # KPI file name: (query over the views, reference column to compare)
    "fleet_utilization": (
        """SELECT 100.0 * SUM(f.mission_hours) / NULLIF(SUM(f.available_hours), 0)
        FROM analytics.fact_vessel_day f JOIN analytics.dim_vessel v USING (vessel_id)
        WHERE f.date >= %(s)s AND f.date < %(e)s
          AND (CAST(%(v)s AS text) IS NULL OR v.vessel_code = CAST(%(v)s AS text))""",
        "fleet_utilization_pct",
    ),
    "total_operating_cost": (
        """SELECT COALESCE(SUM(f.amount_usd), 0)
        FROM analytics.fact_cost f LEFT JOIN analytics.dim_vessel v USING (vessel_id)
        WHERE f.amount_type = 'actual' AND f.date >= %(s)s AND f.date < %(e)s
          AND (CAST(%(v)s AS text) IS NULL OR v.vessel_code = CAST(%(v)s AS text))""",
        "total_operating_cost_usd",
    ),
    "budget_variance": (
        """SELECT 100 * (SUM(f.amount_usd) FILTER (WHERE f.amount_type = 'actual')
                     - SUM(f.amount_usd) FILTER (WHERE f.amount_type = 'budget'))
               / NULLIF(SUM(f.amount_usd) FILTER (WHERE f.amount_type = 'budget'), 0)
        FROM analytics.fact_cost f JOIN analytics.dim_vessel v USING (vessel_id)
        WHERE f.date >= %(s)s AND f.date < %(e)s
          AND (CAST(%(v)s AS text) IS NULL OR v.vessel_code = CAST(%(v)s AS text))""",
        "budget_variance_pct",
    ),
    "fuel_consumption": (
        """SELECT COALESCE(SUM(f.fuel_consumed_m3), 0)
        FROM analytics.fact_fuel f JOIN analytics.dim_vessel v USING (vessel_id)
        WHERE f.date >= %(s)s AND f.date < %(e)s
          AND (CAST(%(v)s AS text) IS NULL OR v.vessel_code = CAST(%(v)s AS text))""",
        "fuel_consumed_m3",
    ),
    "co2_emissions": (
        """SELECT COALESCE(SUM(f.co2_estimated_t), 0)
        FROM analytics.fact_fuel f JOIN analytics.dim_vessel v USING (vessel_id)
        WHERE f.date >= %(s)s AND f.date < %(e)s
          AND (CAST(%(v)s AS text) IS NULL OR v.vessel_code = CAST(%(v)s AS text))""",
        "co2_estimated_t",
    ),
    "mtbf": (
        """SELECT
            (SELECT COALESCE(SUM(r.run_hours), 0)
             FROM analytics.fact_equipment_run r JOIN analytics.dim_vessel v USING (vessel_id)
             WHERE r.date >= %(s)s AND r.date < %(e)s AND r.previous_date >= %(s)s
               AND (CAST(%(v)s AS text) IS NULL OR v.vessel_code = CAST(%(v)s AS text)))
            / NULLIF((SELECT count(*)
             FROM analytics.fact_maintenance_order o JOIN analytics.dim_vessel v USING (vessel_id)
             WHERE o.is_corrective AND o.opened_date >= %(s)s AND o.opened_date < %(e)s
               AND (CAST(%(v)s AS text) IS NULL OR v.vessel_code = CAST(%(v)s AS text))), 0)""",
        "mtbf_h",
    ),
    "mttr": (
        """SELECT AVG(o.downtime_hours)
        FROM analytics.fact_maintenance_order o JOIN analytics.dim_vessel v USING (vessel_id)
        WHERE o.is_corrective AND o.status = 'completed'
          AND o.completed_date >= %(s)s AND o.completed_date < %(e)s
          AND (CAST(%(v)s AS text) IS NULL OR v.vessel_code = CAST(%(v)s AS text))""",
        "mttr_h",
    ),
    "maintenance_compliance": (
        """SELECT 100.0 * count(*) FILTER (WHERE o.is_completed_on_time) / NULLIF(count(*), 0)
        FROM analytics.fact_maintenance_order o JOIN analytics.dim_vessel v USING (vessel_id)
        WHERE o.is_preventive AND o.due_date >= %(s)s AND o.due_date < %(e)s
          AND (CAST(%(v)s AS text) IS NULL OR v.vessel_code = CAST(%(v)s AS text))""",
        "maintenance_compliance_pct",
    ),
    # Missions and HSE (migration 0011). "file#column": one KPI file, several columns.
    "mission_performance#on_time_pct": (
        """SELECT 100.0 * count(*) FILTER (WHERE f.is_on_time) / NULLIF(count(*), 0)
        FROM analytics.fact_mission f JOIN analytics.dim_vessel v USING (vessel_id)
        WHERE f.is_completed AND f.actual_end_date >= %(s)s AND f.actual_end_date < %(e)s
          AND (CAST(%(v)s AS text) IS NULL OR v.vessel_code = CAST(%(v)s AS text))""",
        "on_time_pct",
    ),
    "mission_performance#avg_delay_hours": (
        """SELECT AVG(f.delay_hours)
        FROM analytics.fact_mission f JOIN analytics.dim_vessel v USING (vessel_id)
        WHERE f.is_completed AND f.actual_end_date >= %(s)s AND f.actual_end_date < %(e)s
          AND (CAST(%(v)s AS text) IS NULL OR v.vessel_code = CAST(%(v)s AS text))""",
        "avg_delay_hours",
    ),
    "mission_performance#cost_variance_pct": (
        """SELECT 100 * (SUM(f.actual_cost_usd) - SUM(f.estimated_cost_usd))
               / NULLIF(SUM(f.estimated_cost_usd), 0)
        FROM analytics.fact_mission f JOIN analytics.dim_vessel v USING (vessel_id)
        WHERE f.is_completed AND f.actual_end_date >= %(s)s AND f.actual_end_date < %(e)s
          AND (CAST(%(v)s AS text) IS NULL OR v.vessel_code = CAST(%(v)s AS text))""",
        "cost_variance_pct",
    ),
    **{
        f"hse_rates#{column}": (
            f"""SELECT 200000.0 * (
                SELECT count(*) FROM analytics.fact_hse_event f
                JOIN analytics.dim_vessel v USING (vessel_id)
                WHERE {flag} AND f.date >= %(s)s AND f.date < %(e)s
                  AND (CAST(%(v)s AS text) IS NULL OR v.vessel_code = CAST(%(v)s AS text)))
            / NULLIF((
                SELECT SUM(h.worked_hours) FROM analytics.fact_hse_hours h
                JOIN analytics.dim_vessel v USING (vessel_id)
                WHERE h.month >= %(s)s AND h.month < %(e)s
                  AND (CAST(%(v)s AS text) IS NULL OR v.vessel_code = CAST(%(v)s AS text))), 0)""",  # noqa: E501, S608 - flag: one of the fixed names below
            column,
        )
        for column, flag in (
            ("trir", "f.is_recordable"),
            ("ltir", "f.is_lost_time"),
            ("near_miss_rate", "f.is_near_miss"),
        )
    },
}


def _as_readonly(settings, time_zone: str, query: str, params: dict | None = None) -> list:
    """Rows of a query run as ooad_readonly in the given session time zone."""
    with psycopg.connect(**settings.connect_kwargs()) as connection:
        connection.execute("SET ROLE ooad_readonly")
        connection.execute(f"SET TIME ZONE '{time_zone}'")
        return connection.execute(query, params or {}).fetchall()


def _scalar(settings, query: str) -> int:
    with psycopg.connect(**settings.connect_kwargs()) as connection:
        return connection.execute(query).fetchone()[0]


def _same_places(value: Decimal | None, like: Decimal | None) -> Decimal | None:
    """Round a view total to the decimals the reference query shows."""
    if value is None or like is None:
        return value
    return round(Decimal(value), -like.as_tuple().exponent)


@pytest.mark.parametrize(
    ("view", "source"),
    [
        ("analytics.dim_vessel", "SELECT count(*) FROM vessels"),
        ("analytics.dim_equipment", "SELECT count(*) FROM equipment"),
        ("analytics.dim_cost_category", "SELECT count(*) FROM cost_categories"),
        ("analytics.fact_fuel", "SELECT count(*) FROM fuel_records"),
        (
            "analytics.fact_cost",
            "SELECT (SELECT count(*) FROM operational_costs) + (SELECT count(*) FROM cost_budgets)",
        ),
        ("analytics.fact_maintenance_order", "SELECT count(*) FROM maintenance_orders"),
        ("analytics.fact_mission", "SELECT count(*) FROM missions"),
        ("analytics.fact_hse_event", "SELECT count(*) FROM hse_events"),
        ("analytics.fact_hse_hours", "SELECT count(*) FROM hse_worked_hours"),
        (
            "analytics.fact_equipment_run",
            "SELECT count(*) - count(DISTINCT equipment_id) FROM equipment_readings",
        ),
        (
            "analytics.fact_vessel_day",
            "SELECT (SELECT count(*) FROM vessels) * (SELECT count(*) FROM analytics.dim_date)",
        ),
    ],
)
def test_every_row_reaches_the_star_views(etl_settings, loaded, view, source) -> None:
    rows = _as_readonly(etl_settings, "UTC", f"SELECT count(*) FROM {view}")  # noqa: S608
    assert rows[0][0] == _scalar(etl_settings, source)
    assert rows[0][0] > 0


def test_dim_date_covers_whole_years_around_the_data(etl_settings, loaded) -> None:
    first, last, days = _as_readonly(
        etl_settings, "UTC", "SELECT min(date), max(date), count(*) FROM analytics.dim_date"
    )[0]
    assert (first.month, first.day, last.month, last.day) == (1, 1, 12, 31)
    assert days == (last - first).days + 1
    assert first <= date(2025, 12, 1) and last >= date(2026, 12, 30)


@pytest.mark.parametrize("time_zone", TIME_ZONES)
@pytest.mark.parametrize(("start", "end", "vessel"), SCENARIOS)
@pytest.mark.parametrize("kpi", sorted(STAR_KPI))
def test_star_views_give_the_reference_kpi(
    etl_settings, loaded, kpi, start, end, vessel, time_zone
) -> None:
    query, column = STAR_KPI[kpi]
    with psycopg.connect(**etl_settings.connect_kwargs()) as connection:
        reference = run_query(
            connection,
            KPI_SQL / f"{kpi.split('#')[0]}.sql",
            {"period_start": start, "period_end": end, "vessel_code": vessel},
        )[column]
    star = _as_readonly(etl_settings, time_zone, query, {"s": start, "e": end, "v": vessel})[0][0]
    assert _same_places(star, reference) == reference
