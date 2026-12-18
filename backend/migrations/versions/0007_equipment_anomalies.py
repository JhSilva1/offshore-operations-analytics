"""Table equipment_anomalies: readings flagged by the statistical anomaly detection.

Phase 6, step 6.1 (decision D16). The pipelines command `python -m ooad_pipelines.anomalies`
fills it, replacing every row on each run. The API role ooad_api gets SELECT through the
default privileges set in migration 0004. The generator's answer key (injected_anomaly) is
not copied here: the API must never expose it.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-18
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "equipment_anomalies",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("reading_id", sa.BigInteger(), nullable=False),
        sa.Column("equipment_id", sa.BigInteger(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("kind", sa.String(length=10), nullable=False),
        sa.Column("sensor", sa.String(length=20), nullable=False),
        sa.Column("value", sa.Numeric(precision=8, scale=2), nullable=False),
        sa.Column("baseline", sa.Numeric(precision=8, scale=2), nullable=False),
        sa.Column("score", sa.Numeric(precision=7, scale=2), nullable=False),
        sa.Column("detector_version", sa.String(length=20), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "kind IN ('spike', 'drift')", name=op.f("ck_equipment_anomalies_kind_valid")
        ),
        sa.CheckConstraint(
            "sensor IN ('temperature', 'pressure', 'vibration')",
            name=op.f("ck_equipment_anomalies_sensor_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["equipment_id"],
            ["equipment.id"],
            name=op.f("fk_equipment_anomalies_equipment_id_equipment"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["reading_id"],
            ["equipment_readings.id"],
            name=op.f("fk_equipment_anomalies_reading_id_equipment_readings"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_equipment_anomalies")),
        sa.UniqueConstraint("reading_id", name=op.f("uq_equipment_anomalies_reading_id")),
    )
    op.create_index(
        "ix_equipment_anomalies_equipment_id_recorded_at",
        "equipment_anomalies",
        ["equipment_id", "recorded_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_equipment_anomalies_equipment_id_recorded_at", table_name="equipment_anomalies"
    )
    op.drop_table("equipment_anomalies")
