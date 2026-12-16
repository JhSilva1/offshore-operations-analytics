# ADR-0010: Permissions per endpoint and a least-privilege database role for the API

- **Status:** Accepted
- **Date:** 2026-12-16

## Context

Five roles with 19 permissions are loaded by migration 0003. The API must refuse what a role
may not do, every change must be traceable, and a bug in the API should not be able to destroy
data. Until now the API connected to PostgreSQL as the owner role, which the official image
creates as a superuser.

## Decision

**Permissions in the API**

- `require_permission("resource:action")` is a FastAPI dependency: 401 when nobody is signed
  in, 403 when the role lacks the permission. The user and role are reloaded on every request,
  so a role change or deactivation applies at once, even with a token already issued.
- Every router is listed in `ROUTERS` in `app/main.py`. A test walks every endpoint and fails
  if one is neither public on purpose (health, login, token), signed-in only (`/auth/me`,
  `/auth/logout`), nor protected by a permission.
- Updates write `audit_logs` with only the fields that changed (`{"field": {"before", "after"}}`),
  in the same transaction as the change.
- An administrator cannot deactivate their own account or remove their own Administrator role.

**Database roles**

| Role | Used by | Rights |
| --- | --- | --- |
| Owner (`POSTGRES_USER`, superuser in the image) | migrations (`docker compose run --rm migrate`), ETL, admin commands, tests | everything |
| `ooad_api` (migration 0004) | the running API container | `SELECT` on all tables; `UPDATE` users; `INSERT` audit_logs; `INSERT, UPDATE` vessels and maintenance_orders. No `DELETE`, `TRUNCATE` or DDL |

- New tables are readable by `ooad_api` by default (`ALTER DEFAULT PRIVILEGES`); write rights
  are always granted table by table, in the migration that needs them.
- The role is created `NOLOGIN` without a password; `python -m app.cli set-api-db-password`
  enables login with `POSTGRES_API_PASSWORD` from `.env`. No password is in the repository.
- The API container receives only the `ooad_api` password. The owner password goes only to
  the one-off `migrate` container.

## Consequences

- An SQL injection or a bug in the API cannot delete rows, drop tables or create objects.
  Tests run statements as `ooad_api` and expect PostgreSQL error 42501.
- Migrations no longer run with `docker compose exec backend ...`; they use the `migrate` task.
- Roles belong to the whole PostgreSQL server. Migration 0004 creates `ooad_api` only if it does
  not exist, and its downgrade removes this database's grants but keeps the role.
- A read-only role for Power BI and the AI tools (`ooad_readonly`) follows the same pattern in
  phases 5 and 6.

## Alternatives considered

- **Keep the owner role for the API:** simplest, but any bug or injected query runs as superuser.
- **Row-level security:** finer control, but the MVP has no per-user data separation to enforce.
- **Create the role with a password in the migration:** would put a secret in the repository.
