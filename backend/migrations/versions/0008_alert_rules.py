"""Alerts raised by rules: a key per occurrence, who resolved it, and API writes.

Phase 7, step 7.3 (decision D22). The pipelines command `python -m ooad_pipelines.alerts`
raises and auto-resolves alerts after the ETL. Each occurrence of a condition gets its own
dedup_key (unique per rule), so running the command twice raises nothing new. The API role
gets UPDATE on alerts for acknowledging and resolving them (step 7.4); it still cannot
insert or delete them.

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

API_ROLE = "ooad_api"


def upgrade() -> None:
    # The table has had no writer until now; existing rows (if any) get their id as key.
    op.add_column("alerts", sa.Column("dedup_key", sa.String(length=120), nullable=True))
    op.execute("UPDATE alerts SET dedup_key = 'legacy-' || id WHERE dedup_key IS NULL")
    op.alter_column("alerts", "dedup_key", nullable=False)
    op.create_unique_constraint(
        op.f("uq_alerts_rule_code_dedup_key"), "alerts", ["rule_code", "dedup_key"]
    )
    op.add_column("alerts", sa.Column("resolved_by_user_id", sa.BigInteger(), nullable=True))
    op.create_foreign_key(
        op.f("fk_alerts_resolved_by_user_id_users"),
        "alerts",
        "users",
        ["resolved_by_user_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_check_constraint(
        op.f("ck_alerts_rule_code_valid"),
        "alerts",
        "rule_code IN ('EQUIPMENT_ANOMALY', 'MAINTENANCE_OVERDUE', 'BUDGET_OVERRUN', "
        "'EQUIPMENT_FAILED')",
    )
    op.execute(f"GRANT UPDATE ON alerts TO {API_ROLE}")


def downgrade() -> None:
    op.execute(f"REVOKE UPDATE ON alerts FROM {API_ROLE}")
    op.drop_constraint(op.f("ck_alerts_rule_code_valid"), "alerts", type_="check")
    op.drop_constraint(op.f("fk_alerts_resolved_by_user_id_users"), "alerts", type_="foreignkey")
    op.drop_column("alerts", "resolved_by_user_id")
    op.drop_constraint(op.f("uq_alerts_rule_code_dedup_key"), "alerts", type_="unique")
    op.drop_column("alerts", "dedup_key")
