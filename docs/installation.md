# Installation guide (Windows)

Last reviewed: 2026-12-15 · Covers: phase 2, step 2.4 (database, migrations, backend API)

This guide grows with each step. Right now it starts PostgreSQL and the FastAPI backend.

## 1. Prerequisites

| Tool | Check command | Expected |
| --- | --- | --- |
| Hardware virtualization | Task Manager > Performance > CPU | "Virtualization: Enabled" |
| WSL 2 | `wsl --status` | Default version: 2 |
| Docker Desktop | `docker --version` and `docker run --rm hello-world` | "Hello from Docker!" |
| Git | `git --version` | any recent version |
| uv | `uv --version` | any recent version |
| Python 3.14 | `uv python list --only-installed` | a `cpython-3.14` entry |
| Node.js 26 LTS | `node --version` | `v26.x` |

### Troubleshooting

- **Docker says "Virtualization is disabled in firmware"**: enable hardware virtualization in the BIOS/UEFI. On AMD boards it is called *SVM Mode*; on Intel, *Intel Virtualization Technology* / *VT-x*. On Gigabyte boards with recent BIOS: press `Delete` at boot, `F2` for Advanced Mode, then *Tweaker > Advanced CPU Settings > SVM Mode > Enabled*, `F10` to save.
- **Docker says "Docker VMM cannot use the hypervisor"**: choose *Use a different VMM* and select *WSL 2*.
- **`npm` fails with "execution of scripts is disabled"**: run once, as a normal user: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

## 2. Configure environment variables

Run in PowerShell, from the repository root (`C:\dev\offshore-operations-analytics`):

```powershell
Copy-Item .env.example .env
uv run --no-project python -c "import secrets; print(secrets.token_urlsafe(32))"
notepad .env
```

In `.env`, replace `POSTGRES_PASSWORD=change-me` with the value printed by the second command. Save the file.

`.env` is listed in `.gitignore` and must never be committed.

If port 5432 is taken on Windows (another PostgreSQL, or a port reserved by Windows), set `POSTGRES_HOST_PORT=5433` in `.env`.

To run the backend or its tests outside Docker, also set `POSTGRES_HOST=localhost` and `POSTGRES_PORT` to the same value as `POSTGRES_HOST_PORT`.

## 3. Start the database

```powershell
docker compose up -d
docker compose ps
```

Wait until the `STATUS` column of `ooad-db` shows `(healthy)`. Run `docker compose ps` again if it still shows `(health: starting)`.

## 4. Check the connection

```powershell
docker compose exec db psql -U ooad_app -d ooad -c "SELECT version();"
```

Expected: one row starting with `PostgreSQL 18.`

## 5. Start the backend API

```powershell
docker compose up -d --build
docker compose ps
```

Wait until both `ooad-db` and `ooad-backend` show `(healthy)`. Then open:

- Health check: <http://localhost:8000/api/v1/health> - expected `{"status":"ok","database":"ok"}`
- Interactive API docs (Swagger): <http://localhost:8000/docs>

## 6. Apply database migrations

Migrations create and change the database structure. Run them after the first start and after every pull that adds files to `backend/migrations/versions/`:

```powershell
docker compose exec backend alembic upgrade head
docker compose exec backend alembic current
```

`alembic current` must show the newest revision followed by `(head)`.

After changing backend code, rebuild with `docker compose up -d --build backend`.

## 7. Run the backend tests (outside Docker)

From the `backend` folder, with the database running:

```powershell
Set-Location backend
uv sync
uv run ruff check .
uv run pytest
Set-Location ..
```

Integration tests are skipped automatically when PostgreSQL is not reachable. Details: [testing.md](testing.md).

## 8. Stop everything

```powershell
docker compose down
```

Containers are removed; data is kept in the `ooad_db_data` Docker volume.

> **Warning:** `docker compose down -v` also deletes the volume and every row in the database. Use it only when you deliberately want an empty database.
