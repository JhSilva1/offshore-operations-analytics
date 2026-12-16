"""Core data model: the 20 tables of phases 3 and 4.

Generated with `alembic revision --autogenerate`, then reviewed by hand. Hand-written parts:
- the trigger that makes audit_logs append-only (autogenerate does not handle triggers).

Reference data (roles, permissions, vessel types, ...) is inserted by migration 0003,
not here: schema changes and data changes stay in separate migrations.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-16 13:40:36.236872+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

AUDIT_APPEND_ONLY_FUNCTION = """
CREATE OR REPLACE FUNCTION audit_logs_append_only() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'audit_logs is append-only: % is not allowed', TG_OP
        USING ERRCODE = 'insufficient_privilege';
END;
$$
"""

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "cost_categories",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("code", sa.String(length=20), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_cost_categories")),
        sa.UniqueConstraint("code", name=op.f("uq_cost_categories_code")),
    )
    op.create_table(
        "equipment_types",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("code", sa.String(length=20), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("temperature_min_c", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("temperature_max_c", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("pressure_min_bar", sa.Numeric(precision=7, scale=2), nullable=False),
        sa.Column("pressure_max_bar", sa.Numeric(precision=7, scale=2), nullable=False),
        sa.Column("vibration_max_mm_s", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("maintenance_interval_hours", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "maintenance_interval_hours > 0", name=op.f("ck_equipment_types_interval_positive")
        ),
        sa.CheckConstraint(
            "pressure_min_bar < pressure_max_bar",
            name=op.f("ck_equipment_types_pressure_range_valid"),
        ),
        sa.CheckConstraint(
            "temperature_min_c < temperature_max_c",
            name=op.f("ck_equipment_types_temperature_range_valid"),
        ),
        sa.CheckConstraint(
            "vibration_max_mm_s > 0", name=op.f("ck_equipment_types_vibration_max_positive")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_equipment_types")),
        sa.UniqueConstraint("code", name=op.f("uq_equipment_types_code")),
    )
    op.create_table(
        "etl_runs",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=20), server_default="running", nullable=False),
        sa.Column("seed", sa.Integer(), nullable=True),
        sa.Column("source", sa.String(length=255), nullable=False),
        sa.Column("rows_read", sa.Integer(), server_default="0", nullable=False),
        sa.Column("rows_loaded", sa.Integer(), server_default="0", nullable=False),
        sa.Column("rows_rejected", sa.Integer(), server_default="0", nullable=False),
        sa.Column("report_path", sa.String(length=255), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "status IN ('running', 'succeeded', 'failed')", name=op.f("ck_etl_runs_status_valid")
        ),
        sa.CheckConstraint(
            "finished_at IS NULL OR finished_at >= started_at",
            name=op.f("ck_etl_runs_finished_after_started"),
        ),
        sa.CheckConstraint(
            "rows_read >= 0 AND rows_loaded >= 0 AND rows_rejected >= 0",
            name=op.f("ck_etl_runs_row_counts_not_negative"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_etl_runs")),
    )
    op.create_index(op.f("ix_etl_runs_started_at"), "etl_runs", ["started_at"], unique=False)
    op.create_table(
        "maintenance_types",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("code", sa.String(length=20), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("is_planned", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_maintenance_types")),
        sa.UniqueConstraint("code", name=op.f("uq_maintenance_types_code")),
    )
    op.create_table(
        "mission_types",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("code", sa.String(length=30), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_mission_types")),
        sa.UniqueConstraint("code", name=op.f("uq_mission_types_code")),
    )
    op.create_table(
        "permissions",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.CheckConstraint("code ~ '^[a-z_]+:[a-z_]+$'", name=op.f("ck_permissions_code_format")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_permissions")),
        sa.UniqueConstraint("code", name=op.f("uq_permissions_code")),
    )
    op.create_table(
        "roles",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("name", sa.String(length=50), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_roles")),
        sa.UniqueConstraint("name", name=op.f("uq_roles_name")),
    )
    op.create_table(
        "vessel_types",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("code", sa.String(length=10), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_vessel_types")),
        sa.UniqueConstraint("code", name=op.f("uq_vessel_types_code")),
    )
    op.create_table(
        "role_permissions",
        sa.Column("role_id", sa.BigInteger(), nullable=False),
        sa.Column("permission_id", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(
            ["permission_id"],
            ["permissions.id"],
            name=op.f("fk_role_permissions_permission_id_permissions"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["role_id"],
            ["roles.id"],
            name=op.f("fk_role_permissions_role_id_roles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("role_id", "permission_id", name=op.f("pk_role_permissions")),
    )
    op.create_table(
        "users",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=150), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role_id", sa.BigInteger(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("failed_login_count", sa.SmallInteger(), server_default="0", nullable=False),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "failed_login_count >= 0", name=op.f("ck_users_failed_login_count_not_negative")
        ),
        sa.ForeignKeyConstraint(
            ["role_id"], ["roles.id"], name=op.f("fk_users_role_id_roles"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
    )
    op.create_index(op.f("ix_users_role_id"), "users", ["role_id"], unique=False)
    op.create_index(
        "uq_users_email_lower", "users", [sa.literal_column("lower(email)")], unique=True
    )
    op.create_table(
        "vessels",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("code", sa.String(length=20), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("vessel_type_id", sa.BigInteger(), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="standby", nullable=False),
        sa.Column("deadweight_t", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("deck_area_m2", sa.Numeric(precision=8, scale=2), nullable=True),
        sa.Column("fuel_capacity_m3", sa.Numeric(precision=8, scale=2), nullable=False),
        sa.Column("crew_capacity", sa.SmallInteger(), nullable=False),
        sa.Column("build_year", sa.SmallInteger(), nullable=False),
        sa.Column("home_port", sa.String(length=100), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("code LIKE 'SIM-%%'", name=op.f("ck_vessels_code_is_simulated")),
        sa.CheckConstraint(
            "status IN ('operating', 'standby', 'maintenance', 'dry_dock', 'inactive')",
            name=op.f("ck_vessels_status_valid"),
        ),
        sa.CheckConstraint(
            "build_year BETWEEN 1980 AND 2030", name=op.f("ck_vessels_build_year_range")
        ),
        sa.CheckConstraint("crew_capacity > 0", name=op.f("ck_vessels_crew_capacity_positive")),
        sa.CheckConstraint("deadweight_t > 0", name=op.f("ck_vessels_deadweight_positive")),
        sa.CheckConstraint(
            "deck_area_m2 IS NULL OR deck_area_m2 > 0", name=op.f("ck_vessels_deck_area_positive")
        ),
        sa.CheckConstraint("fuel_capacity_m3 > 0", name=op.f("ck_vessels_fuel_capacity_positive")),
        sa.ForeignKeyConstraint(
            ["vessel_type_id"],
            ["vessel_types.id"],
            name=op.f("fk_vessels_vessel_type_id_vessel_types"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_vessels")),
        sa.UniqueConstraint("code", name=op.f("uq_vessels_code")),
        sa.UniqueConstraint("name", name=op.f("uq_vessels_name")),
    )
    op.create_index(op.f("ix_vessels_status"), "vessels", ["status"], unique=False)
    op.create_index(op.f("ix_vessels_vessel_type_id"), "vessels", ["vessel_type_id"], unique=False)
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("user_id", sa.BigInteger(), nullable=True),
        sa.Column("action", sa.String(length=20), nullable=False),
        sa.Column("entity_type", sa.String(length=50), nullable=True),
        sa.Column("entity_id", sa.BigInteger(), nullable=True),
        sa.Column("ip_address", postgresql.INET(), nullable=True),
        sa.Column("user_agent", sa.String(length=255), nullable=True),
        sa.Column("changes", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.CheckConstraint(
            "action IN ('LOGIN', 'LOGIN_FAILED', 'LOGOUT', 'CREATE', 'UPDATE', 'DELETE', 'EXPORT', 'AI_QUERY')",
            name=op.f("ck_audit_logs_action_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_audit_logs_user_id_users"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audit_logs")),
    )
    op.create_index(op.f("ix_audit_logs_occurred_at"), "audit_logs", ["occurred_at"], unique=False)
    op.create_index(
        "ix_audit_logs_user_id_occurred_at", "audit_logs", ["user_id", "occurred_at"], unique=False
    )
    # Hand-written: audit_logs accepts INSERT only, for every database user.
    op.execute(AUDIT_APPEND_ONLY_FUNCTION)
    op.execute(
        "CREATE TRIGGER trg_audit_logs_no_update_delete BEFORE UPDATE OR DELETE ON audit_logs "
        "FOR EACH ROW EXECUTE FUNCTION audit_logs_append_only()"
    )
    op.execute(
        "CREATE TRIGGER trg_audit_logs_no_truncate BEFORE TRUNCATE ON audit_logs "
        "FOR EACH STATEMENT EXECUTE FUNCTION audit_logs_append_only()"
    )
    op.create_table(
        "cost_budgets",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("vessel_id", sa.BigInteger(), nullable=False),
        sa.Column("cost_category_id", sa.BigInteger(), nullable=False),
        sa.Column("budget_month", sa.Date(), nullable=False),
        sa.Column("amount", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("currency", sa.CHAR(length=3), server_default="USD", nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("currency = 'USD'", name=op.f("ck_cost_budgets_currency_usd")),
        sa.CheckConstraint(
            "EXTRACT(DAY FROM budget_month) = 1", name=op.f("ck_cost_budgets_month_starts_on_day_1")
        ),
        sa.CheckConstraint("amount >= 0", name=op.f("ck_cost_budgets_amount_not_negative")),
        sa.ForeignKeyConstraint(
            ["cost_category_id"],
            ["cost_categories.id"],
            name=op.f("fk_cost_budgets_cost_category_id_cost_categories"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["vessel_id"],
            ["vessels.id"],
            name=op.f("fk_cost_budgets_vessel_id_vessels"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_cost_budgets")),
        sa.UniqueConstraint(
            "vessel_id",
            "cost_category_id",
            "budget_month",
            name=op.f("uq_cost_budgets_vessel_id_cost_category_id_budget_month"),
        ),
    )
    op.create_table(
        "equipment",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("code", sa.String(length=30), nullable=False),
        sa.Column("vessel_id", sa.BigInteger(), nullable=False),
        sa.Column("equipment_type_id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("manufacturer", sa.String(length=100), nullable=False),
        sa.Column("installed_on", sa.Date(), nullable=False),
        sa.Column(
            "operating_hours", sa.Numeric(precision=10, scale=1), server_default="0", nullable=False
        ),
        sa.Column("criticality", sa.String(length=10), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="operational", nullable=False),
        sa.Column("last_maintenance_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_maintenance_due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("code LIKE 'SIM-%%'", name=op.f("ck_equipment_code_is_simulated")),
        sa.CheckConstraint(
            "criticality IN ('low', 'medium', 'high', 'critical')",
            name=op.f("ck_equipment_criticality_valid"),
        ),
        sa.CheckConstraint(
            "status IN ('operational', 'degraded', 'failed', 'under_maintenance', 'decommissioned')",
            name=op.f("ck_equipment_status_valid"),
        ),
        sa.CheckConstraint(
            "operating_hours >= 0", name=op.f("ck_equipment_operating_hours_not_negative")
        ),
        sa.ForeignKeyConstraint(
            ["equipment_type_id"],
            ["equipment_types.id"],
            name=op.f("fk_equipment_equipment_type_id_equipment_types"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["vessel_id"],
            ["vessels.id"],
            name=op.f("fk_equipment_vessel_id_vessels"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_equipment")),
        sa.UniqueConstraint("code", name=op.f("uq_equipment_code")),
    )
    op.create_index(
        op.f("ix_equipment_equipment_type_id"), "equipment", ["equipment_type_id"], unique=False
    )
    op.create_index(
        "ix_equipment_vessel_id_status", "equipment", ["vessel_id", "status"], unique=False
    )
    op.create_table(
        "missions",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("code", sa.String(length=20), nullable=False),
        sa.Column("vessel_id", sa.BigInteger(), nullable=False),
        sa.Column("mission_type_id", sa.BigInteger(), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="planned", nullable=False),
        sa.Column("planned_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("planned_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actual_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("actual_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("estimated_cost_usd", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("actual_cost_usd", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("origin", sa.String(length=100), nullable=False),
        sa.Column("destination", sa.String(length=100), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        postgresql.ExcludeConstraint(
            (sa.column("vessel_id"), "="),
            (
                sa.text(
                    "tstzrange(COALESCE(actual_start, planned_start), COALESCE(actual_end, planned_end), '[)')"
                ),
                "&&",
            ),
            where=sa.text("status <> 'cancelled'"),
            using="gist",
            name="ex_missions_vessel_no_overlap",
        ),
        sa.CheckConstraint(
            "status <> 'completed' OR (actual_start IS NOT NULL AND actual_end IS NOT NULL)",
            name=op.f("ck_missions_completed_has_dates"),
        ),
        sa.CheckConstraint(
            "status IN ('planned', 'in_progress', 'completed', 'cancelled')",
            name=op.f("ck_missions_status_valid"),
        ),
        sa.CheckConstraint(
            "actual_end IS NULL OR (actual_start IS NOT NULL AND actual_end > actual_start)",
            name=op.f("ck_missions_actual_range_valid"),
        ),
        sa.CheckConstraint(
            "estimated_cost_usd >= 0 AND (actual_cost_usd IS NULL OR actual_cost_usd >= 0)",
            name=op.f("ck_missions_costs_not_negative"),
        ),
        sa.CheckConstraint(
            "planned_end > planned_start", name=op.f("ck_missions_planned_range_valid")
        ),
        sa.ForeignKeyConstraint(
            ["mission_type_id"],
            ["mission_types.id"],
            name=op.f("fk_missions_mission_type_id_mission_types"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["vessel_id"],
            ["vessels.id"],
            name=op.f("fk_missions_vessel_id_vessels"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_missions")),
        sa.UniqueConstraint("code", name=op.f("uq_missions_code")),
    )
    op.create_index(
        op.f("ix_missions_mission_type_id"), "missions", ["mission_type_id"], unique=False
    )
    op.create_index(op.f("ix_missions_vessel_id"), "missions", ["vessel_id"], unique=False)
    op.create_table(
        "alerts",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("rule_code", sa.String(length=50), nullable=False),
        sa.Column("severity", sa.String(length=10), nullable=False),
        sa.Column("vessel_id", sa.BigInteger(), nullable=True),
        sa.Column("equipment_id", sa.BigInteger(), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("triggered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("acknowledged_by_user_id", sa.BigInteger(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "context",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "severity IN ('info', 'warning', 'critical')", name=op.f("ck_alerts_severity_valid")
        ),
        sa.CheckConstraint(
            "resolved_at IS NULL OR resolved_at >= triggered_at",
            name=op.f("ck_alerts_resolved_after_triggered"),
        ),
        sa.ForeignKeyConstraint(
            ["acknowledged_by_user_id"],
            ["users.id"],
            name=op.f("fk_alerts_acknowledged_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["equipment_id"],
            ["equipment.id"],
            name=op.f("fk_alerts_equipment_id_equipment"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["vessel_id"],
            ["vessels.id"],
            name=op.f("fk_alerts_vessel_id_vessels"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_alerts")),
    )
    op.create_index(op.f("ix_alerts_equipment_id"), "alerts", ["equipment_id"], unique=False)
    op.create_index(
        "ix_alerts_open_severity",
        "alerts",
        ["severity"],
        unique=False,
        postgresql_where=sa.text("resolved_at IS NULL"),
    )
    op.create_index(op.f("ix_alerts_triggered_at"), "alerts", ["triggered_at"], unique=False)
    op.create_index(op.f("ix_alerts_vessel_id"), "alerts", ["vessel_id"], unique=False)
    op.create_table(
        "equipment_readings",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("equipment_id", sa.BigInteger(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("temperature_c", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("pressure_bar", sa.Numeric(precision=7, scale=2), nullable=False),
        sa.Column("vibration_mm_s", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("operating_hours", sa.Numeric(precision=10, scale=1), nullable=False),
        sa.Column("injected_anomaly", sa.Boolean(), server_default="false", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "operating_hours >= 0", name=op.f("ck_equipment_readings_operating_hours_not_negative")
        ),
        sa.CheckConstraint(
            "vibration_mm_s >= 0", name=op.f("ck_equipment_readings_vibration_not_negative")
        ),
        sa.ForeignKeyConstraint(
            ["equipment_id"],
            ["equipment.id"],
            name=op.f("fk_equipment_readings_equipment_id_equipment"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_equipment_readings")),
        sa.UniqueConstraint(
            "equipment_id",
            "recorded_at",
            name=op.f("uq_equipment_readings_equipment_id_recorded_at"),
        ),
    )
    op.create_index(
        op.f("ix_equipment_readings_recorded_at"),
        "equipment_readings",
        ["recorded_at"],
        unique=False,
    )
    op.create_table(
        "fuel_records",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("vessel_id", sa.BigInteger(), nullable=False),
        sa.Column("mission_id", sa.BigInteger(), nullable=True),
        sa.Column("record_date", sa.Date(), nullable=False),
        sa.Column("operating_mode", sa.String(length=20), nullable=False),
        sa.Column("operating_hours", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("fuel_type", sa.String(length=10), server_default="MGO", nullable=False),
        sa.Column("fuel_consumed_m3", sa.Numeric(precision=10, scale=3), nullable=False),
        sa.Column("fuel_price_usd_per_m3", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column(
            "fuel_cost_usd",
            sa.Numeric(precision=14, scale=2),
            sa.Computed("round(fuel_consumed_m3 * fuel_price_usd_per_m3, 2)", persisted=True),
            nullable=False,
        ),
        sa.Column("distance_nm", sa.Numeric(precision=8, scale=1), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("fuel_type IN ('MGO')", name=op.f("ck_fuel_records_fuel_type_valid")),
        sa.CheckConstraint(
            "operating_mode IN ('transit', 'dp_operation', 'standby', 'port')",
            name=op.f("ck_fuel_records_operating_mode_valid"),
        ),
        sa.CheckConstraint(
            "distance_nm IS NULL OR distance_nm >= 0",
            name=op.f("ck_fuel_records_distance_not_negative"),
        ),
        sa.CheckConstraint(
            "fuel_consumed_m3 >= 0", name=op.f("ck_fuel_records_consumption_not_negative")
        ),
        sa.CheckConstraint(
            "fuel_price_usd_per_m3 > 0", name=op.f("ck_fuel_records_price_positive")
        ),
        sa.CheckConstraint(
            "operating_hours > 0 AND operating_hours <= 24",
            name=op.f("ck_fuel_records_hours_in_day"),
        ),
        sa.ForeignKeyConstraint(
            ["mission_id"],
            ["missions.id"],
            name=op.f("fk_fuel_records_mission_id_missions"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["vessel_id"],
            ["vessels.id"],
            name=op.f("fk_fuel_records_vessel_id_vessels"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_fuel_records")),
        sa.UniqueConstraint(
            "vessel_id",
            "record_date",
            "operating_mode",
            name=op.f("uq_fuel_records_vessel_id_record_date_operating_mode"),
        ),
    )
    op.create_index(
        op.f("ix_fuel_records_mission_id"), "fuel_records", ["mission_id"], unique=False
    )
    op.create_index(
        op.f("ix_fuel_records_record_date"), "fuel_records", ["record_date"], unique=False
    )
    op.create_table(
        "maintenance_orders",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("code", sa.String(length=20), nullable=False),
        sa.Column("equipment_id", sa.BigInteger(), nullable=False),
        sa.Column("maintenance_type_id", sa.BigInteger(), nullable=False),
        sa.Column("priority", sa.String(length=10), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="open", nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("failure_mode", sa.String(length=100), nullable=True),
        sa.Column("opened_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("downtime_hours", sa.Numeric(precision=8, scale=2), nullable=True),
        sa.Column(
            "labor_cost", sa.Numeric(precision=14, scale=2), server_default="0", nullable=False
        ),
        sa.Column(
            "parts_cost", sa.Numeric(precision=14, scale=2), server_default="0", nullable=False
        ),
        sa.Column("created_by_user_id", sa.BigInteger(), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "priority IN ('low', 'medium', 'high', 'critical')",
            name=op.f("ck_maintenance_orders_priority_valid"),
        ),
        sa.CheckConstraint(
            "status <> 'completed' OR completed_at IS NOT NULL",
            name=op.f("ck_maintenance_orders_completed_has_date"),
        ),
        sa.CheckConstraint(
            "status IN ('open', 'scheduled', 'in_progress', 'completed', 'cancelled')",
            name=op.f("ck_maintenance_orders_status_valid"),
        ),
        sa.CheckConstraint(
            "completed_at IS NULL OR (started_at IS NOT NULL AND completed_at >= started_at)",
            name=op.f("ck_maintenance_orders_complete_after_start"),
        ),
        sa.CheckConstraint(
            "downtime_hours IS NULL OR downtime_hours >= 0",
            name=op.f("ck_maintenance_orders_downtime_valid"),
        ),
        sa.CheckConstraint(
            "labor_cost >= 0 AND parts_cost >= 0",
            name=op.f("ck_maintenance_orders_costs_not_negative"),
        ),
        sa.CheckConstraint(
            "started_at IS NULL OR started_at >= opened_at",
            name=op.f("ck_maintenance_orders_start_after_open"),
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name=op.f("fk_maintenance_orders_created_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["equipment_id"],
            ["equipment.id"],
            name=op.f("fk_maintenance_orders_equipment_id_equipment"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["maintenance_type_id"],
            ["maintenance_types.id"],
            name=op.f("fk_maintenance_orders_maintenance_type_id_maintenance_types"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_maintenance_orders")),
        sa.UniqueConstraint("code", name=op.f("uq_maintenance_orders_code")),
    )
    op.create_index(
        "ix_maintenance_orders_equipment_id_status",
        "maintenance_orders",
        ["equipment_id", "status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_maintenance_orders_maintenance_type_id"),
        "maintenance_orders",
        ["maintenance_type_id"],
        unique=False,
    )
    op.create_index(
        "ix_maintenance_orders_open_due_date",
        "maintenance_orders",
        ["due_date"],
        unique=False,
        postgresql_where=sa.text("status IN ('open', 'scheduled', 'in_progress')"),
    )
    op.create_table(
        "operational_costs",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("vessel_id", sa.BigInteger(), nullable=True),
        sa.Column("cost_category_id", sa.BigInteger(), nullable=False),
        sa.Column("cost_center", sa.String(length=20), nullable=False),
        sa.Column("incurred_on", sa.Date(), nullable=False),
        sa.Column("amount", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("currency", sa.CHAR(length=3), server_default="USD", nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column("maintenance_order_id", sa.BigInteger(), nullable=True),
        sa.Column("fuel_record_id", sa.BigInteger(), nullable=True),
        sa.Column("source", sa.String(length=20), server_default="manual", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("currency = 'USD'", name=op.f("ck_operational_costs_currency_usd")),
        sa.CheckConstraint(
            "source IN ('generated', 'manual')", name=op.f("ck_operational_costs_source_valid")
        ),
        sa.CheckConstraint("amount >= 0", name=op.f("ck_operational_costs_amount_not_negative")),
        sa.CheckConstraint(
            "maintenance_order_id IS NULL OR fuel_record_id IS NULL",
            name=op.f("ck_operational_costs_single_origin"),
        ),
        sa.ForeignKeyConstraint(
            ["cost_category_id"],
            ["cost_categories.id"],
            name=op.f("fk_operational_costs_cost_category_id_cost_categories"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["fuel_record_id"],
            ["fuel_records.id"],
            name=op.f("fk_operational_costs_fuel_record_id_fuel_records"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["maintenance_order_id"],
            ["maintenance_orders.id"],
            name=op.f("fk_operational_costs_maintenance_order_id_maintenance_orders"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["vessel_id"],
            ["vessels.id"],
            name=op.f("fk_operational_costs_vessel_id_vessels"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_operational_costs")),
        sa.UniqueConstraint("fuel_record_id", name=op.f("uq_operational_costs_fuel_record_id")),
    )
    op.create_index(
        "ix_operational_costs_cost_category_id_incurred_on",
        "operational_costs",
        ["cost_category_id", "incurred_on"],
        unique=False,
    )
    op.create_index(
        op.f("ix_operational_costs_incurred_on"), "operational_costs", ["incurred_on"], unique=False
    )
    op.create_index(
        op.f("ix_operational_costs_maintenance_order_id"),
        "operational_costs",
        ["maintenance_order_id"],
        unique=False,
    )
    op.create_index(
        "ix_operational_costs_vessel_id_incurred_on",
        "operational_costs",
        ["vessel_id", "incurred_on"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_operational_costs_vessel_id_incurred_on", table_name="operational_costs")
    op.drop_index(op.f("ix_operational_costs_maintenance_order_id"), table_name="operational_costs")
    op.drop_index(op.f("ix_operational_costs_incurred_on"), table_name="operational_costs")
    op.drop_index(
        "ix_operational_costs_cost_category_id_incurred_on", table_name="operational_costs"
    )
    op.drop_table("operational_costs")
    op.drop_index(
        "ix_maintenance_orders_open_due_date",
        table_name="maintenance_orders",
        postgresql_where=sa.text("status IN ('open', 'scheduled', 'in_progress')"),
    )
    op.drop_index(
        op.f("ix_maintenance_orders_maintenance_type_id"), table_name="maintenance_orders"
    )
    op.drop_index("ix_maintenance_orders_equipment_id_status", table_name="maintenance_orders")
    op.drop_table("maintenance_orders")
    op.drop_index(op.f("ix_fuel_records_record_date"), table_name="fuel_records")
    op.drop_index(op.f("ix_fuel_records_mission_id"), table_name="fuel_records")
    op.drop_table("fuel_records")
    op.drop_index(op.f("ix_equipment_readings_recorded_at"), table_name="equipment_readings")
    op.drop_table("equipment_readings")
    op.drop_index(op.f("ix_alerts_vessel_id"), table_name="alerts")
    op.drop_index(op.f("ix_alerts_triggered_at"), table_name="alerts")
    op.drop_index(
        "ix_alerts_open_severity",
        table_name="alerts",
        postgresql_where=sa.text("resolved_at IS NULL"),
    )
    op.drop_index(op.f("ix_alerts_equipment_id"), table_name="alerts")
    op.drop_table("alerts")
    op.drop_index(op.f("ix_missions_vessel_id"), table_name="missions")
    op.drop_index(op.f("ix_missions_mission_type_id"), table_name="missions")
    op.drop_table("missions")
    op.drop_index("ix_equipment_vessel_id_status", table_name="equipment")
    op.drop_index(op.f("ix_equipment_equipment_type_id"), table_name="equipment")
    op.drop_table("equipment")
    op.drop_table("cost_budgets")
    op.drop_index("ix_audit_logs_user_id_occurred_at", table_name="audit_logs")
    op.drop_index(op.f("ix_audit_logs_occurred_at"), table_name="audit_logs")
    op.drop_table("audit_logs")  # also drops its triggers
    op.execute("DROP FUNCTION IF EXISTS audit_logs_append_only()")
    op.drop_index(op.f("ix_vessels_vessel_type_id"), table_name="vessels")
    op.drop_index(op.f("ix_vessels_status"), table_name="vessels")
    op.drop_table("vessels")
    op.drop_index("uq_users_email_lower", table_name="users")
    op.drop_index(op.f("ix_users_role_id"), table_name="users")
    op.drop_table("users")
    op.drop_table("role_permissions")
    op.drop_table("vessel_types")
    op.drop_table("roles")
    op.drop_table("permissions")
    op.drop_table("mission_types")
    op.drop_table("maintenance_types")
    op.drop_index(op.f("ix_etl_runs_started_at"), table_name="etl_runs")
    op.drop_table("etl_runs")
    op.drop_table("equipment_types")
    op.drop_table("cost_categories")
