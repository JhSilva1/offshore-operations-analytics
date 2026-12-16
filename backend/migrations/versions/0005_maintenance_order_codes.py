"""Sequence for the codes of maintenance orders created in the application.

Orders loaded by the ETL keep the generator's codes (SIM-MO-00001 ...). Orders opened in the
application get SIM-MO-A00001, SIM-MO-A00002 ... from this sequence, so the two can never
collide, even when the ETL loads a new dataset later. A sequence also makes the next code
safe when two users open orders at the same moment.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-16
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SEQUENCE = "maintenance_order_app_code_seq"


def upgrade() -> None:
    op.execute(f"CREATE SEQUENCE {SEQUENCE} START 1 MINVALUE 1 MAXVALUE 99999 NO CYCLE")
    op.execute(f"GRANT USAGE ON SEQUENCE {SEQUENCE} TO ooad_api")  # nextval() for the API role


def downgrade() -> None:
    op.execute(f"DROP SEQUENCE {SEQUENCE}")
