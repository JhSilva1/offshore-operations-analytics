# Project status

Last updated: 2026-12-16

## Current phase

**Phase 3 - Data engineering**, step 3.2: synthetic data generator.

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
| 2026-12-16 | Step 3.1 - Core data model: 20 tables (migration `0002`), reference data (migration `0003`), generated data dictionary | `alembic current` showed `0003 (head)` in Docker; `pytest` 27 passed on Windows against PostgreSQL 18; commit `c7f0342` |

## In progress

Step 3.2 - Synthetic data generator (`pipelines/`), see `docs/simulation-assumptions.md`. Done when:

- [ ] `uv run pytest` passes in `pipelines/` (25 tests).
- [ ] `uv run python -m ooad_pipelines.generate --seed 42` writes 8 CSV files, `injected_issues.csv` and `manifest.json` to `data/raw/`.
- [ ] CI green, including the new Pipelines job. CI for step 3.1 (`c7f0342`) also still to be confirmed.

## Next steps

1. Step 3.3: ETL - validation, duplicates, missing values, idempotent load into PostgreSQL, `etl_runs` log, quality report.
2. Step 3.4: KPI definitions and groundwork, building on `docs/simulation-assumptions.md`.

## Pending decisions

None.

## Known issues

- Lesson learned (2026-12-16): a green CI that only *builds* images did not catch a broken runtime. The Docker job now also runs a smoke test inside each image, and Dependabot no longer proposes Python minor or Node major upgrades.

- The generator writes byte-identical files for the same seed on Linux (tests and CI). It has not yet been compared on Windows: row counts there should match `docs/simulation-assumptions.md`.
- On the owner's machine, Windows does not allow binding port 5432, so `.env` uses `POSTGRES_HOST_PORT=5433`.
- The official PostgreSQL image creates `ooad_app` as a superuser. Fine for local development; a least-privilege application role is planned for phase 4 (auth and RBAC).
- `btree_gist` must be allow-listed on Azure Database for PostgreSQL before migrations run there (phase 8).
- Pytest shows 2 deprecation warnings that come from dependencies (FastAPI telemetry import and the Starlette test client using `httpx`). They do not affect the tests.

## Commands

See `docs/installation.md`. Short version, from the repository root:

```powershell
docker compose up -d --build   # start db + backend + frontend (http://localhost:8080)
docker compose exec backend alembic upgrade head   # apply migrations (now up to 0003)
docker compose ps              # both must be "healthy"
docker compose down            # stop, keeps data
```

Generator, from `pipelines/`:

```powershell
uv run pytest
uv run python -m ooad_pipelines.generate --seed 42   # CSV files in data/raw/
```

Backend checks, from `backend/`:

```powershell
uv run ruff check .
uv run pytest
```
