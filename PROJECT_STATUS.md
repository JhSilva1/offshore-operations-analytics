# Project status

Last updated: 2026-12-16

## Current phase

**Phase 4 - MVP**, step 4.1: sign-in (Argon2 passwords, JWT in an httpOnly cookie, lockout, rate limit, audit).

## Completed

| Date | Step | Evidence |
| --- | --- | --- |
| 2026-12-15 | Phase 1 - Planning approved (decisions D1 to D7) | Planning document approved by the owner |
| 2026-12-15 | Windows environment ready: SVM enabled in BIOS, WSL 2, Docker 29.10.1, Compose v5.8.1, uv 0.13.15, Python 3.14.11, Node 26.13.1, npm 11.20.0 | `hello-world` container ran in Docker Desktop |
| 2026-12-15 | Step 2.1 - Repository skeleton, context files and first ADRs | Commit `c92a66c` pushed to GitHub |
| 2026-12-15 | Step 2.2 - PostgreSQL 18 in Docker Compose | `ooad-db` healthy; `SELECT version()` returned PostgreSQL 18.7; test table survived `down`/`up`; commit `dd0caf2` |
| 2026-12-15 | Step 2.3 - FastAPI skeleton with `/api/v1/health` | Ruff clean; `pytest` 6 passed on Windows against PostgreSQL 18.7; both containers healthy; `/health` returned ok, and 503 with the db stopped; commit `8f32bfb` |
| 2026-12-15 | Step 2.4 - Alembic and migration `0001` (`btree_gist`, `analytics` schema) | `alembic current` showed `0001 (head)` in Docker; `pytest` 10 passed on Windows, including the migration round trip on `ooad_test`; `/health` returned 503 with the db stopped (curl); commit `f6dcc03` |
| 2026-12-15 | Step 2.5 - React frontend, nginx `/api` proxy, CORS | All 3 containers healthy on Windows; `npm test` 3 passed; `npm run build` OK (Vite 8.4.4); `pytest` 11 passed; commit `d2792a1` |
| 2026-12-15 | Step 2.6 - GitHub Actions CI and Dependabot | CI #1 on `266c574`: 4 jobs green (backend 29s, frontend 22s, Docker 25s, Gitleaks 12s) |
| 2026-12-16 | Fix: backend image back to Python 3.14; image smoke tests in CI; Dependabot ignores runtime upgrades | All 3 containers healthy; CI #12 green on `6d21529` |
| 2026-12-16 | Dependabot updates merged: FastAPI 0.168, `@types/node` 26, `actions/checkout` v7, `actions/setup-node` v7 | `pytest` 11 passed and `npm test` 3 passed on Windows after `git pull` |
| 2026-12-16 | Step 3.1 - Core data model: 20 tables (migration `0002`), reference data (migration `0003`), generated data dictionary | `alembic current` showed `0003 (head)` in Docker; `pytest` 27 passed on Windows against PostgreSQL 18; commit `c7f0342`; CI #13 green |
| 2026-12-16 | Step 3.2 - Synthetic data generator (`pipelines/`) | `pytest` 25 passed on Windows; same row counts and identical SHA-256 checksums on Windows and Linux for seed 42; commit `906fe03`; CI #14 green (5 jobs) |
| 2026-12-16 | Step 3.3 - ETL: validation, cleaning, idempotent load, quality report, `etl_runs` log | `pytest` 49 passed on Windows (no skips); ETL on the development database read 91,424, loaded 91,105, rejected 129; second run 0 inserted and 0 updated; `etl_runs` 2 rows `succeeded`; commit `a54f23e`; CI #15 green |
| 2026-12-16 | Step 3.4 - KPI catalog and reference SQL queries | `pytest` 74 passed on Windows; `ooad_pipelines.kpi` on the development database returned the catalog values; commit `edefc0a`; CI #16 green |
| 2026-12-16 | **Phase 3 done** - gate met: full simulated dataset loaded, generator and ETL tests pass, quality report generated | Steps 3.1 to 3.4 above |
| 2026-12-16 | Phase 4 plan approved: 12 steps; decisions D8 (token in httpOnly cookie), D9 (60-minute session, no refresh token), D10 (demo users from the command line), D11 (MVP edits: vessels and maintenance orders only) | Owner approval in chat |

## In progress

Step 4.1 - Sign-in, see ADR-0009. Done when:

- [ ] `JWT_SECRET_KEY` and `DEMO_USERS_PASSWORD` set in `.env`; backend container healthy after `docker compose up -d --build`.
- [ ] `uv run pytest` passes in `backend/` (66 tests, including 18 sign-in API tests against PostgreSQL 18).
- [ ] `uv run python -m app.cli create-demo-users` creates the 5 demo accounts.
- [ ] In Swagger (`/docs`): Authorize with a demo account, then `GET /api/v1/auth/me` returns 200.
- [ ] The sixth wrong login within a minute returns 429.
- [ ] CI green.

## Next steps

Phase 4 plan (approved 2026-12-16):

1. 4.2 Permissions per role on every endpoint (401/403), audit of every change, least-privilege database user.
2. 4.3 Dashboard API: the 8 KPIs from the reference queries, monthly trend, vessel comparison; test API = SQL.
3. 4.4 Fleet API (list, detail, filters, create and edit for Administrator and Operations Manager, CSV).
4. 4.5 Equipment API (by vessel, latest readings, simulated ranges, status).
5. 4.6 Maintenance API (orders, filters, overdue, create and update, MTBF and MTTR per equipment).
6. 4.7 Fuel and costs API (daily and monthly fuel, CO2, costs by category, vessel and cost center, monthly budget variance, CSV).
7. 4.8 Frontend shell: routes, login page, sidebar, loading, empty and error states.
8. 4.9 Executive dashboard page.
9. 4.10 Fleet and equipment pages.
10. 4.11 Maintenance, fuel and costs pages.
11. 4.12 MVP acceptance checklist (clean Windows install, 80% coverage in `domain/`, Swagger examples, READMEs).

## Pending decisions

None.

## Known issues

- Lesson learned (2026-12-16): a green CI that only *builds* images did not catch a broken runtime. The Docker job now also runs a smoke test inside each image, and Dependabot no longer proposes Python minor or Node major upgrades.

- On the owner's machine, Windows does not allow binding port 5432, so `.env` uses `POSTGRES_HOST_PORT=5433`.
- The official PostgreSQL image creates `ooad_app` as a superuser. Fine for local development; a least-privilege application role is planned for phase 4 (auth and RBAC).
- `btree_gist` must be allow-listed on Azure Database for PostgreSQL before migrations run there (phase 8).
- Pytest shows deprecation warnings that come from dependencies: the Starlette test client using `httpx`, and slowapi 0.1.10 calling `asyncio.iscoroutinefunction`, which Python 3.16 removes. Nothing breaks on Python 3.14; slowapi must be updated or replaced before any move to 3.16.

## Commands

See `docs/installation.md`. Short version, from the repository root:

```powershell
docker compose up -d --build   # start db + backend + frontend (http://localhost:8080)
docker compose exec backend alembic upgrade head   # apply migrations (now up to 0003)
docker compose ps              # both must be "healthy"
docker compose down            # stop, keeps data
```

Generator and ETL, from `pipelines/`:

```powershell
uv run pytest
uv run python -m ooad_pipelines.generate --seed 42   # CSV files in data/raw/
uv run python -m ooad_pipelines.etl                  # clean and load into the database
uv run python -m ooad_pipelines.kpi                  # KPI reference queries, read-only
```

Backend checks, from `backend/`:

```powershell
uv run ruff check .
uv run pytest
uv run python -m app.cli create-demo-users   # one demo account per role (DEMO_USERS_PASSWORD)
```
