"""Database foundation: btree_gist extension and analytics schema.

- btree_gist lets an EXCLUDE constraint mix "=" on a plain column with "&&" on a time range.
  It will prevent two overlapping missions for the same vessel (phase 3).
- The analytics schema will hold the views read by the dashboard API and Power BI (phase 5).

Revision ID: 0001
Revises:
Create Date: 2026-12-15
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    op.execute("CREATE SCHEMA IF NOT EXISTS analytics")
    op.execute(
        "COMMENT ON SCHEMA analytics IS "
        "'Read-only analytical views for the dashboard API and Power BI. Simulated data.'"
    )


def downgrade() -> None:
    # No CASCADE: if views already exist in the schema, this fails instead of silently
    # deleting them. Drop the views in their own migration first.
    op.execute("DROP SCHEMA IF EXISTS analytics")
    op.execute("DROP EXTENSION IF EXISTS btree_gist")
