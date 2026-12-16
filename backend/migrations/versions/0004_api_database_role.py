"""Least-privilege database role for the running API: ooad_api.

The owner role (POSTGRES_USER in .env, which the PostgreSQL image makes a superuser) keeps
running migrations, the ETL and admin commands. The API process connects as ooad_api, which
can read every table but write only where the MVP needs it, and can never delete, truncate
or change the schema. A bug or an injected query in the API is limited to these rights.

The role is created without a password and without LOGIN. `python -m app.cli
set-api-db-password` turns on LOGIN with the password from POSTGRES_API_PASSWORD, so no
password is ever stored in the repository.

Roles belong to the whole PostgreSQL server, not to one database, so the role is created only
if missing (test databases share it), and downgrade removes this database's grants but keeps
the role (other databases may use it).

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-16
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

API_ROLE = "ooad_api"

# Writes the API needs in the MVP (decision D11: no deletes). Everything else is read-only.
WRITES = {
    "users": "UPDATE",  # last login, failed attempts, lock, role and active flag
    "audit_logs": "INSERT",  # append-only: the trigger also refuses UPDATE and DELETE
    "vessels": "INSERT, UPDATE",  # fleet module, step 4.4
    "maintenance_orders": "INSERT, UPDATE",  # maintenance module, step 4.6
}


def upgrade() -> None:
    op.execute(
        f"""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{API_ROLE}') THEN
                CREATE ROLE {API_ROLE} NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE;
            END IF;
        END
        $$;
        """
    )
    op.execute(
        f"""
        DO $$
        BEGIN
            EXECUTE format('GRANT CONNECT ON DATABASE %I TO {API_ROLE}', current_database());
        END
        $$;
        """
    )
    op.execute(f"GRANT USAGE ON SCHEMA public, analytics TO {API_ROLE}")
    op.execute(f"GRANT SELECT ON ALL TABLES IN SCHEMA public, analytics TO {API_ROLE}")
    for table, privileges in WRITES.items():
        op.execute(f"GRANT {privileges} ON {table} TO {API_ROLE}")
    # Tables created later by the same owner (future migrations) are readable by default;
    # write rights are always granted explicitly, table by table.
    op.execute(
        f"ALTER DEFAULT PRIVILEGES IN SCHEMA public, analytics GRANT SELECT ON TABLES TO {API_ROLE}"
    )


def downgrade() -> None:
    op.execute(
        f"ALTER DEFAULT PRIVILEGES IN SCHEMA public, analytics REVOKE SELECT ON TABLES FROM {API_ROLE}"
    )
    op.execute(f"REVOKE ALL ON ALL TABLES IN SCHEMA public, analytics FROM {API_ROLE}")
    op.execute(f"REVOKE USAGE ON SCHEMA public, analytics FROM {API_ROLE}")
    op.execute(
        f"""
        DO $$
        BEGIN
            EXECUTE format('REVOKE CONNECT ON DATABASE %I FROM {API_ROLE}', current_database());
        END
        $$;
        """
    )
