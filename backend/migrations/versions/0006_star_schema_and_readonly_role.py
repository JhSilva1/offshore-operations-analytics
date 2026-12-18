"""Star schema for BI (views in the analytics schema) and the read-only role ooad_readonly.

Phase 5, decisions D12 and D14. Four dimensions and five facts, all plain views over the
tables the ETL and the API fill, so they are always current and the ETL does not change.
Power BI (and later the AI tools) connects as ooad_readonly, which can read these views and
nothing else: not the tables behind them, not users, not audit logs.

Every timestamp becomes a date in UTC, the same calendar the KPI reference queries in
analytics/sql/kpi/ use, whatever the time zone of the session that reads the view (Power BI
does not set one). Decimal columns keep full precision; rounding is left to the report.

Each fact is built so that adding its rows over whole UTC days gives the reference query's
value for any period that starts and ends on a day boundary (docs/bi.md has the measures):
- fact_vessel_day splits mission time into UTC days, so utilization adds up by day;
- fact_equipment_run holds the hour-meter rise between two readings, counted only when both
  readings fall in the period (equal to "highest minus lowest reading" while hour meters
  never go back, which the ETL data guarantees);
- fact_cost holds actual cost lines and monthly budgets in one table, told apart by
  amount_type.

The role is created without a password and without LOGIN. `python -m app.cli
set-readonly-db-password` turns on LOGIN with POSTGRES_READONLY_PASSWORD from .env. Roles
belong to the whole server, so downgrade removes this database's grants but keeps the role.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-17
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

READONLY_ROLE = "ooad_readonly"

# Dimensions first: fact_vessel_day reads dim_date. Downgrade drops them in reverse order.
VIEWS = {
    "dim_date": """
        WITH data_dates AS (
            SELECT min(record_date) AS first_day, max(record_date) AS last_day FROM fuel_records
            UNION ALL
            SELECT min(incurred_on), max(incurred_on) FROM operational_costs
            UNION ALL
            SELECT min(budget_month), max(budget_month) FROM cost_budgets
            UNION ALL
            SELECT min((recorded_at AT TIME ZONE 'UTC')::date),
                   max((recorded_at AT TIME ZONE 'UTC')::date)
            FROM equipment_readings
            UNION ALL
            SELECT min((opened_at AT TIME ZONE 'UTC')::date),
                   max(GREATEST(due_date, (completed_at AT TIME ZONE 'UTC')::date))
            FROM maintenance_orders
            UNION ALL
            SELECT min((actual_start AT TIME ZONE 'UTC')::date),
                   max((COALESCE(actual_end, planned_end) AT TIME ZONE 'UTC')::date)
            FROM missions
        ),
        bounds AS (
            -- Whole calendar years around the data; today's year when there is no data yet.
            SELECT
                make_date(
                    COALESCE(extract(year FROM min(first_day)),
                             extract(year FROM (now() AT TIME ZONE 'UTC')))::int, 1, 1)
                    AS first_day,
                make_date(
                    COALESCE(extract(year FROM max(last_day)),
                             extract(year FROM (now() AT TIME ZONE 'UTC')))::int, 12, 31)
                    AS last_day
            FROM data_dates
        )
        SELECT
            d::date AS date,
            extract(year FROM d)::int AS year,
            extract(quarter FROM d)::int AS quarter,
            extract(month FROM d)::int AS month,
            date_trunc('month', d)::date AS month_start,
            to_char(d, 'YYYY-MM') AS year_month,
            to_char(d, 'Mon YYYY') AS month_label,
            extract(day FROM d)::int AS day_of_month,
            extract(isodow FROM d)::int AS iso_weekday
        FROM bounds,
             generate_series(bounds.first_day, bounds.last_day, interval '1 day') AS d
    """,
    "dim_vessel": """
        SELECT
            v.id AS vessel_id,
            v.code AS vessel_code,
            v.name AS vessel_name,
            vt.code AS vessel_type_code,
            vt.name AS vessel_type_name,
            v.status,
            v.home_port,
            v.build_year,
            v.deadweight_t,
            v.is_active
        FROM vessels v
        JOIN vessel_types vt ON vt.id = v.vessel_type_id
    """,
    "dim_equipment": """
        SELECT
            e.id AS equipment_id,
            e.code AS equipment_code,
            e.name AS equipment_name,
            et.code AS equipment_type_code,
            et.name AS equipment_type_name,
            e.manufacturer,
            e.criticality,
            e.status,
            v.code AS vessel_code
        FROM equipment e
        JOIN equipment_types et ON et.id = e.equipment_type_id
        JOIN vessels v ON v.id = e.vessel_id
    """,
    "dim_cost_category": """
        SELECT
            cc.id AS cost_category_id,
            cc.code AS cost_category_code,
            cc.name AS cost_category_name
        FROM cost_categories cc
    """,
    "fact_vessel_day": """
        -- One row per vessel and UTC day. Mission hours: time on missions that are completed
        -- or in progress, cut at the day's edges (KPI fleet utilization).
        WITH days AS (
            SELECT
                date,
                date::timestamp AT TIME ZONE 'UTC' AS start_at,
                (date + 1)::timestamp AT TIME ZONE 'UTC' AS end_at
            FROM analytics.dim_date
        )
        SELECT
            v.id AS vessel_id,
            d.date,
            CAST(24 AS numeric) AS available_hours,
            -- FILTER: LEAST and GREATEST skip NULLs, so a day without a mission would
            -- otherwise count as 24 hours.
            COALESCE(SUM(
                GREATEST(0, extract(epoch FROM
                    LEAST(COALESCE(m.actual_end, m.planned_end), d.end_at)
                    - GREATEST(m.actual_start, d.start_at)
                ) / 3600)
            ) FILTER (WHERE m.id IS NOT NULL), 0) AS mission_hours
        FROM vessels v
        CROSS JOIN days d
        LEFT JOIN missions m
            ON m.vessel_id = v.id
           AND m.status IN ('completed', 'in_progress')
           AND m.actual_start < d.end_at
           AND COALESCE(m.actual_end, m.planned_end) > d.start_at
        GROUP BY v.id, d.date
    """,
    "fact_fuel": """
        -- One row per fuel record. CO2 is an estimate: 0.85 t/m3 assumed density times
        -- 3.206 t CO2 per t of fuel (EU MRV default factor), as in co2_emissions.sql.
        SELECT
            fr.id AS fuel_record_id,
            fr.vessel_id,
            fr.record_date AS date,
            fr.operating_mode,
            fr.operating_mode <> 'port' AS is_at_sea,
            fr.operating_hours,
            fr.fuel_consumed_m3,
            fr.fuel_consumed_m3 * 0.85 * 3.206 AS co2_estimated_t,
            fr.fuel_price_usd_per_m3,
            fr.fuel_cost_usd,
            fr.distance_nm
        FROM fuel_records fr
    """,
    "fact_cost": """
        -- Actual cost lines (one row each, head office lines have no vessel) and monthly
        -- budgets (one row per vessel, category and month, dated on the 1st), in USD.
        SELECT
            'actual' AS amount_type,
            oc.id AS source_id,
            oc.vessel_id,
            oc.cost_category_id,
            oc.cost_center,
            oc.incurred_on AS date,
            oc.amount AS amount_usd,
            oc.source,
            oc.maintenance_order_id
        FROM operational_costs oc
        UNION ALL
        SELECT
            'budget',
            cb.id,
            cb.vessel_id,
            cb.cost_category_id,
            NULL,
            cb.budget_month,
            cb.amount,
            NULL,
            NULL
        FROM cost_budgets cb
    """,
    "fact_maintenance_order": """
        -- One row per order, with its three dates in UTC: opened (failures, MTBF), due
        -- (compliance) and completed (MTTR).
        SELECT
            mo.id AS order_id,
            mo.code AS order_code,
            mo.equipment_id,
            e.vessel_id,
            mt.code AS maintenance_type_code,
            mt.is_planned,
            mt.code = 'CORRECTIVE' AS is_corrective,
            mt.code = 'PREVENTIVE' AS is_preventive,
            mo.priority,
            mo.status,
            (mo.opened_at AT TIME ZONE 'UTC')::date AS opened_date,
            mo.due_date,
            (mo.completed_at AT TIME ZONE 'UTC')::date AS completed_date,
            COALESCE(
                mo.status = 'completed'
                AND (mo.completed_at AT TIME ZONE 'UTC')::date <= mo.due_date,
                false
            ) AS is_completed_on_time,
            mo.downtime_hours,
            mo.labor_cost AS labor_cost_usd,
            mo.parts_cost AS parts_cost_usd
        FROM maintenance_orders mo
        JOIN maintenance_types mt ON mt.id = mo.maintenance_type_id
        JOIN equipment e ON e.id = mo.equipment_id
    """,
    "fact_equipment_run": """
        -- One row per reading that has an earlier one: the hour-meter rise since that
        -- reading. A period counts a row when both readings fall inside it (KPI MTBF).
        SELECT
            reading_id,
            equipment_id,
            vessel_id,
            date,
            previous_date,
            run_hours
        FROM (
            SELECT
                r.id AS reading_id,
                r.equipment_id,
                e.vessel_id,
                (r.recorded_at AT TIME ZONE 'UTC')::date AS date,
                (lag(r.recorded_at) OVER w AT TIME ZONE 'UTC')::date AS previous_date,
                r.operating_hours - lag(r.operating_hours) OVER w AS run_hours
            FROM equipment_readings r
            JOIN equipment e ON e.id = r.equipment_id
            WINDOW w AS (PARTITION BY r.equipment_id ORDER BY r.recorded_at, r.id)
        ) readings
        WHERE previous_date IS NOT NULL
    """,
}


def upgrade() -> None:
    for name, body in VIEWS.items():
        op.execute(f"CREATE VIEW analytics.{name} AS {body}")
    op.execute(
        f"""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{READONLY_ROLE}') THEN
                CREATE ROLE {READONLY_ROLE} NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE;
            END IF;
            EXECUTE format('GRANT CONNECT ON DATABASE %I TO {READONLY_ROLE}', current_database());
        END
        $$;
        """
    )
    # The views run with their owner's rights, so reading them needs no right on the tables.
    op.execute(f"GRANT USAGE ON SCHEMA analytics TO {READONLY_ROLE}")
    op.execute(f"GRANT SELECT ON ALL TABLES IN SCHEMA analytics TO {READONLY_ROLE}")
    op.execute(
        f"ALTER DEFAULT PRIVILEGES IN SCHEMA analytics GRANT SELECT ON TABLES TO {READONLY_ROLE}"
    )


def downgrade() -> None:
    op.execute(
        f"ALTER DEFAULT PRIVILEGES IN SCHEMA analytics REVOKE SELECT ON TABLES FROM {READONLY_ROLE}"
    )
    op.execute(f"REVOKE ALL ON ALL TABLES IN SCHEMA analytics FROM {READONLY_ROLE}")
    op.execute(f"REVOKE USAGE ON SCHEMA analytics FROM {READONLY_ROLE}")
    op.execute(
        f"""
        DO $$
        BEGIN
            EXECUTE format('REVOKE CONNECT ON DATABASE %I FROM {READONLY_ROLE}', current_database());
        END
        $$;
        """
    )
    for name in reversed(VIEWS):
        op.execute(f"DROP VIEW analytics.{name}")
