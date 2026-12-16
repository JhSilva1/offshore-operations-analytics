# Project status

Last updated: 2026-12-15

## Current phase

**Phase 2 - Technical foundation: complete.** Next: phase 3 - data engineering.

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
| 2026-12-16 | Dependabot updates merged: FastAPI 0.168, `@types/node` 26, `actions/checkout` v7, `actions/setup-node` v7 | `pytest` 11 passed and `npm test` 3 passed on Windows after `git pull` |

## In progress

Fix after merging the Dependabot PR that changed the backend image to `python:3.15-slim`: the backend container became unhealthy. Done when:

- [ ] `backend/Dockerfile` is back on `python:3.14-slim` and `docker compose ps` shows all 3 containers healthy.
- [ ] CI is green, including the new image smoke tests.

## Next steps

1. Phase 3 - Data engineering: data model migrations (20 tables), synthetic data generator with seed, ETL with validation and quality report.

## Pending decisions

None.

## Known issues

- Lesson learned (2026-12-16): a green CI that only *builds* images did not catch a broken runtime. The Docker job now also runs a smoke test inside each image, and Dependabot no longer proposes Python minor or Node major upgrades.

- On the owner's machine, Windows does not allow binding port 5432, so `.env` uses `POSTGRES_HOST_PORT=5433`.
- The official PostgreSQL image creates `ooad_app` as a superuser. Fine for local development; a least-privilege application role is planned for phase 4 (auth and RBAC).
- `btree_gist` must be allow-listed on Azure Database for PostgreSQL before migrations run there (phase 8).
- Pytest shows 2 deprecation warnings that come from dependencies (FastAPI telemetry import and the Starlette test client using `httpx`). They do not affect the tests.

## Commands

See `docs/installation.md`. Short version, from the repository root:

```powershell
docker compose up -d --build   # start db + backend + frontend (http://localhost:8080)
docker compose exec backend alembic upgrade head   # apply migrations
docker compose ps              # both must be "healthy"
docker compose down            # stop, keeps data
```

Backend checks, from `backend/`:

```powershell
uv run ruff check .
uv run pytest
```
