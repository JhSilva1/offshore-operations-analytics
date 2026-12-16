# Project status

Last updated: 2026-12-15

## Current phase

**Phase 2 - Technical foundation**, step 2.2: PostgreSQL 18 in Docker Compose.

## Completed

| Date | Step | Evidence |
| --- | --- | --- |
| 2026-12-15 | Phase 1 - Planning approved (decisions D1 to D7) | Planning document approved by the owner |
| 2026-12-15 | Step 2.1 - Repository skeleton, context files and first ADRs | First commit on `main` |
| 2026-12-15 | Windows environment ready: SVM enabled in BIOS, WSL 2, Docker 29.10.1, Compose v5.8.1, uv 0.13.15, Python 3.14.11, Node 26.13.1, npm 11.20.0 | `hello-world` container ran in Docker Desktop |

## In progress

Step 2.2 - `docker-compose.yml` with PostgreSQL 18, persistent volume and health check. Done when:

- [ ] `docker compose ps` shows `ooad-db` as `healthy`.
- [ ] `SELECT version();` returns PostgreSQL 18.
- [ ] A test table survives `docker compose down` followed by `docker compose up -d`.

## Next steps

1. Step 2.3: FastAPI skeleton with `/health` checking the database connection.
2. Step 2.4: Alembic configured and first empty migration applied.
3. Step 2.5: React + Vite + Tailwind skeleton served by Docker Compose.
4. Step 2.6: GitHub Actions CI running Ruff and Pytest.

## Pending decisions

None.

## Known issues

None.

## Commands

See `docs/installation.md`. Short version, from the repository root:

```powershell
docker compose up -d      # start
docker compose ps         # status
docker compose down       # stop, keeps data
```
