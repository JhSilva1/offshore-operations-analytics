"""Star schema for missions and HSE: three more fact views in the analytics schema.

Phase 7, step 7.8 (decision D23: a Power BI page for missions and HSE). Same rules as
migration 0006: plain views, dates in UTC, full precision, read by ooad_readonly through the
default privileges of 0006. Each fact adds up over whole UTC days (or months, for hours) to the
reference queries mission_performance.sql and hse_rates.sql (docs/bi.md).

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-28
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

VIEWS = {
    "fact_mission": """
        -- One row per mission. Completed missions count on actual_end_date (KPI mission
        -- performance); delay and cost variance are only filled for them.
        SELECT
            m.id AS mission_id,
            m.code AS mission_code,
            m.vessel_id,
            mt.code AS mission_type_code,
            mt.name AS mission_type_name,
            m.status,
            m.status = 'completed' AS is_completed,
            (m.planned_start AT TIME ZONE 'UTC')::date AS planned_start_date,
            (m.planned_end AT TIME ZONE 'UTC')::date AS planned_end_date,
            (m.actual_end AT TIME ZONE 'UTC')::date AS actual_end_date,
            COALESCE(m.status = 'completed' AND m.actual_end <= m.planned_end, false)
                AS is_on_time,
            CASE WHEN m.status = 'completed' THEN
                GREATEST(EXTRACT(EPOCH FROM (m.actual_end - m.planned_end)), 0) / 3600.0
            END AS delay_hours,
            m.estimated_cost_usd,
            m.actual_cost_usd
        FROM missions m
        JOIN mission_types mt ON mt.id = m.mission_type_id
    """,
    "fact_hse_event": """
        -- One row per HSE event, on its UTC date.
        SELECT
            e.id AS event_id,
            e.code AS event_code,
            e.vessel_id,
            (e.occurred_at AT TIME ZONE 'UTC')::date AS date,
            e.event_type,
            e.severity,
            e.event_type IN ('medical_treatment', 'lost_time_injury') AS is_recordable,
            e.event_type = 'lost_time_injury' AS is_lost_time,
            e.event_type = 'near_miss' AS is_near_miss,
            COALESCE(e.lost_days, 0) AS lost_days,
            e.status
        FROM hse_events e
    """,
    "fact_hse_hours": """
        -- Hours worked per vessel and month; month is the first day, which joins dim_date.
        SELECT
            h.vessel_id,
            h.month,
            h.person_days,
            h.worked_hours
        FROM hse_worked_hours h
    """,
}


def upgrade() -> None:
    for name, body in VIEWS.items():
        op.execute(f"CREATE VIEW analytics.{name} AS {body}")


def downgrade() -> None:
    for name in reversed(VIEWS):
        op.execute(f"DROP VIEW analytics.{name}")
