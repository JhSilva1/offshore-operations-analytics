# Project status

Last updated: 2026-12-15

## Current phase

**Phase 2 - Technical foundation**, step 2.3: FastAPI skeleton with `/api/v1/health`.

## Completed

| Date | Step | Evidence |
| --- | --- | --- |
| 2026-12-15 | Phase 1 - Planning approved (decisions D1 to D7) | Planning document approved by the owner |
| 2026-12-15 | Windows environment ready: SVM enabled in BIOS, WSL 2, Docker 29.10.1, Compose v5.8.1, uv 0.13.15, Python 3.14.11, Node 26.13.1, npm 11.20.0 | `hello-world` container ran in Docker Desktop |
| 2026-12-15 | Step 2.1 - Repository skeleton, context files and first ADRs | Commit `c92a66c` pushed to GitHub |
| 2026-12-15 | Step 2.2 - PostgreSQL 18 in Docker Compose | `ooad-db` healthy; `SELECT version()` returned PostgreSQL 18.7; test table survived `down`/`up`; commit `dd0caf2` |

## In progress

Step 2.3 - FastAPI backend skeleton. Done when:

- [ ] `uv run ruff check .` and `uv run pytest` pass in `backend/`, including the 2 integration tests.
- [ ] `docker compose ps` shows `ooad-db` and `ooad-backend` as `healthy`.
- [ ] `http://localhost:8000/api/v1/health` returns `{"status":"ok","database":"ok"}`.
- [ ] Stopping the database makes `/api/v1/health` return HTTP 503.

## Next steps

1. Step 2.4: Alembic configured and first migration applied.
2. Step 2.5: React + Vite + Tailwind skeleton served by Docker Compose.
3. Step 2.6: GitHub Actions CI running Ruff and Pytest.

## Pending decisions

None.

## Known issues

- On the owner's machine, Windows does not allow binding port 5432, so `.env` uses `POSTGRES_HOST_PORT=5433`.
- Pytest shows 2 deprecation warnings that come from dependencies (FastAPI telemetry import and the Starlette test client using `httpx`). They do not affect the tests.

## Commands

See `docs/installation.md`. Short version, from the repository root:

```powershell
docker compose up -d --build   # start db + backend
docker compose ps              # both must be "healthy"
docker compose down            # stop, keeps data
```

Backend checks, from `backend/`:

```powershell
uv run ruff check .
uv run pytest
```
