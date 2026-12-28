"""HSE: simulated safety events and worked hours per vessel and month.

Phase 7, step 7.6. Loaded by the ETL from hse_events.csv and hse_worked_hours.csv. The API
role reads them through the default privileges of migration 0004 (SELECT on new tables); it
cannot write them.

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "hse_worked_hours",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("vessel_id", sa.BigInteger(), nullable=False),
        sa.Column("month", sa.Date(), nullable=False),
        sa.Column("person_days", sa.Integer(), nullable=False),
        sa.Column("worked_hours", sa.Numeric(precision=12, scale=1), nullable=False),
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
            "EXTRACT(DAY FROM month) = 1", name=op.f("ck_hse_worked_hours_month_first_day")
        ),
        sa.CheckConstraint(
            "person_days >= 0", name=op.f("ck_hse_worked_hours_person_days_not_negative")
        ),
        sa.CheckConstraint(
            "worked_hours >= 0", name=op.f("ck_hse_worked_hours_worked_hours_not_negative")
        ),
        sa.ForeignKeyConstraint(
            ["vessel_id"],
            ["vessels.id"],
            name=op.f("fk_hse_worked_hours_vessel_id_vessels"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_hse_worked_hours")),
        sa.UniqueConstraint("vessel_id", "month", name=op.f("uq_hse_worked_hours_vessel_id_month")),
    )
    op.create_index(op.f("ix_hse_worked_hours_month"), "hse_worked_hours", ["month"], unique=False)
    op.create_table(
        "hse_events",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("code", sa.String(length=20), nullable=False),
        sa.Column("vessel_id", sa.BigInteger(), nullable=False),
        sa.Column("mission_id", sa.BigInteger(), nullable=True),
        sa.Column("equipment_id", sa.BigInteger(), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("event_type", sa.String(length=30), nullable=False),
        sa.Column("severity", sa.String(length=10), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("lost_days", sa.SmallInteger(), nullable=True),
        sa.Column("status", sa.String(length=10), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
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
            "(event_type = 'lost_time_injury') = (lost_days IS NOT NULL AND lost_days > 0)",
            name=op.f("ck_hse_events_lost_days_only_for_lti"),
        ),
        sa.CheckConstraint(
            "(status = 'closed') = (closed_at IS NOT NULL)",
            name=op.f("ck_hse_events_closed_has_closed_at"),
        ),
        sa.CheckConstraint(
            "event_type IN ('observation', 'near_miss', 'first_aid', 'medical_treatment', 'lost_time_injury', 'property_damage', 'environmental')",
            name=op.f("ck_hse_events_event_type_valid"),
        ),
        sa.CheckConstraint(
            "severity IN ('low', 'medium', 'high')", name=op.f("ck_hse_events_severity_valid")
        ),
        sa.CheckConstraint("status IN ('open', 'closed')", name=op.f("ck_hse_events_status_valid")),
        sa.CheckConstraint(
            "closed_at IS NULL OR closed_at >= occurred_at", name=op.f("ck_hse_events_closed_after")
        ),
        sa.ForeignKeyConstraint(
            ["equipment_id"],
            ["equipment.id"],
            name=op.f("fk_hse_events_equipment_id_equipment"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["mission_id"],
            ["missions.id"],
            name=op.f("fk_hse_events_mission_id_missions"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["vessel_id"],
            ["vessels.id"],
            name=op.f("fk_hse_events_vessel_id_vessels"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_hse_events")),
        sa.UniqueConstraint("code", name=op.f("uq_hse_events_code")),
    )
    op.create_index(op.f("ix_hse_events_occurred_at"), "hse_events", ["occurred_at"], unique=False)
    op.create_index(op.f("ix_hse_events_vessel_id"), "hse_events", ["vessel_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_hse_events_vessel_id"), table_name="hse_events")
    op.drop_index(op.f("ix_hse_events_occurred_at"), table_name="hse_events")
    op.drop_table("hse_events")
    op.drop_index(op.f("ix_hse_worked_hours_month"), table_name="hse_worked_hours")
    op.drop_table("hse_worked_hours")
