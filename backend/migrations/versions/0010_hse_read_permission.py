"""Permission hse:read, for every role.

Phase 7, step 7.7: the HSE page and API. HSE events and rates are read by everyone signed in,
like the other operational data; nobody edits them in the application (they come from the
pipeline).

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ROLES = ("Administrator", "Operations Manager", "Maintenance Analyst", "Data Analyst", "Viewer")


def upgrade() -> None:
    op.execute(
        "INSERT INTO permissions (code, description) "
        "VALUES ('hse:read', 'View HSE events and rates')"
    )
    op.get_bind().execute(
        sa.text(
            "INSERT INTO role_permissions (role_id, permission_id) "
            "SELECT r.id, p.id FROM roles r JOIN permissions p ON p.code = 'hse:read' "
            "WHERE r.name = ANY(:roles)"
        ),
        {"roles": list(ROLES)},
    )


def downgrade() -> None:
    op.execute(
        "DELETE FROM role_permissions WHERE permission_id = "
        "(SELECT id FROM permissions WHERE code = 'hse:read')"
    )
    op.execute("DELETE FROM permissions WHERE code = 'hse:read'")
