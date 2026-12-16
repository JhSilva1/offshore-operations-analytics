# Project status

Last updated: 2026-12-15

## Current phase

**Phase 2 - Technical foundation**, step 2.4: Alembic and the first migration.

## Completed

| Date | Step | Evidence |
| --- | --- | --- |
| 2026-12-15 | Phase 1 - Planning approved (decisions D1 to D7) | Planning document approved by the owner |
| 2026-12-15 | Windows environment ready: SVM enabled in BIOS, WSL 2, Docker 29.10.1, Compose v5.8.1, uv 0.13.15, Python 3.14.11, Node 26.13.1, npm 11.20.0 | `hello-world` container ran in Docker Desktop |
| 2026-12-15 | Step 2.1 - Repository skeleton, context files and first ADRs | Commit `c92a66c` pushed to GitHub |
| 2026-12-15 | Step 2.2 - PostgreSQL 18 in Docker Compose | `ooad-db` healthy; `SELECT version()` returned PostgreSQL 18.7; test table survived `down`/`up`; commit `dd0caf2` |
| 2026-12-15 | Step 2.3 - FastAPI skeleton with `/api/v1/health` | Ruff clean; `pytest` 6 passed on Windows against PostgreSQL 18.7; both containers healthy; `/health` returned ok, and 503 with the db stopped; commit `8f32bfb` |

## In progress

Step 2.4 - Alembic configured, first migration (`0001`: `btree_gist` extension and `analytics` schema). Done when:

- [ ] `docker compose exec backend alembic upgrade head` runs and `alembic current` shows `0001 (head)`.
- [ ] `uv run pytest` passes in `backend/`: 10 tests, including the migration round trip on the disposable `ooad_test` database.

## Next steps

1. Step 2.5: React + Vite + Tailwind skeleton served by Docker Compose.
2. Step 2.6: GitHub Actions CI running Ruff and Pytest.

## Pending decisions

None.

## Known issues

- On the owner's machine, Windows does not allow binding port 5432, so `.env` uses `POSTGRES_HOST_PORT=5433`.
- The official PostgreSQL image creates `ooad_app` as a superuser. Fine for local development; a least-privilege application role is planned for phase 4 (auth and RBAC).
- `btree_gist` must be allow-listed on Azure Database for PostgreSQL before migrations run there (phase 8).
- Pytest shows 2 deprecation warnings that come from dependencies (FastAPI telemetry import and the Starlette test client using `httpx`). They do not affect the tests.

## Commands

See `docs/installation.md`. Short version, from the repository root:

```powershell
docker compose up -d --build   # start db + backend
docker compose exec backend alembic upgrade head   # apply migrations
docker compose ps              # both must be "healthy"
docker compose down            # stop, keeps data
```

Backend checks, from `backend/`:

```powershell
uv run ruff check .
uv run pytest
```
