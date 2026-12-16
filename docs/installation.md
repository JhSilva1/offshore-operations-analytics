# Installation guide (Windows)

Last reviewed: 2026-12-15 · Covers: phase 2, step 2.5 (database, migrations, backend API, frontend)

This guide grows with each step. Right now it starts PostgreSQL, the FastAPI backend and the React frontend.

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

Then set the sign-in values (ADR-0009). Run the command again for a new value:

```powershell
uv run --no-project python -c "import secrets; print(secrets.token_urlsafe(64))"
notepad .env
```

- `JWT_SECRET_KEY`: the value just printed. The API refuses to start while it is missing, shorter than 32 characters or `change-me`.
- `JWT_ACCESS_TOKEN_EXPIRE_MINUTES=60`.
- `DEMO_USERS_PASSWORD`: a password of your choice with at least 12 characters, for the demo accounts (step 6).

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

## 5. Start the backend API and the frontend

```powershell
docker compose up -d --build
docker compose ps
```

Wait until `ooad-db`, `ooad-backend` and `ooad-frontend` all show `(healthy)`. Then open:

- Web portal: <http://localhost:8080> - the System status card must show API `online` and Database `connected`

- Health check: <http://localhost:8000/api/v1/health> - expected `{"status":"ok","database":"ok"}`
- Interactive API docs (Swagger): <http://localhost:8000/docs>

## 6. Apply database migrations

Migrations create and change the database structure. Run them after the first start and after every pull that adds files to `backend/migrations/versions/`:

```powershell
docker compose exec backend alembic upgrade head
docker compose exec backend alembic current
```

`alembic current` must show the newest revision followed by `(head)`.

After changing code, rebuild only what changed: `docker compose up -d --build backend` or `docker compose up -d --build frontend`.

In Docker, the browser calls the API through nginx on port 8080 (`/api/...`), so it never talks to port 8000 directly. See [ADR-0006](decisions/ADR-0006-same-origin-api-proxy.md).

## 7. Run the tests (outside Docker)

From the `backend` folder, with the database running:

```powershell
Set-Location backend
uv sync
uv run ruff check .
uv run pytest
Set-Location ..
```

Integration tests are skipped automatically when PostgreSQL is not reachable.

Frontend, from the `frontend` folder:

```powershell
Set-Location frontend
npm ci
npm run typecheck
npm test
npm run build
Set-Location ..
```

Details: [testing.md](testing.md).

### Generate the simulated data

From the `pipelines` folder (no database needed):

```powershell
Set-Location pipelines
uv sync
uv run pytest
uv run python -m ooad_pipelines.generate --seed 42
Set-Location ..
```

The CSV files, `injected_issues.csv` and `manifest.json` go to `data/raw/`, which git ignores. Running it again with the same seed overwrites them with identical files. What the data contains: [simulation-assumptions.md](simulation-assumptions.md).

### Load the simulated data into the database

With the database running and migrations applied (step 6), from the `pipelines` folder:

```powershell
Set-Location pipelines
uv run python -m ooad_pipelines.etl
Set-Location ..
```

The quality report goes to `data/processed/quality_report.md`. Running the ETL again changes nothing. Details: [etl.md](etl.md).

### Create users

From the `backend` folder, with the database running and migrations applied:

```powershell
Set-Location backend
uv run python -m app.cli create-demo-users
Set-Location ..
```

This creates one account per role, all with the `DEMO_USERS_PASSWORD` from `.env`:
`demo.admin@ooad.example`, `demo.operations@ooad.example`, `demo.maintenance@ooad.example`,
`demo.analyst@ooad.example` and `demo.viewer@ooad.example`. Running it again creates only the
missing ones. For a personal account, use `uv run python -m app.cli create-user --email ... --name "..." --role Administrator`; it asks for the password.

To try the API: open <http://localhost:8000/docs>, click **Authorize**, enter a demo e-mail as
`username` and the password, then call `GET /api/v1/auth/me`.

### Frontend with hot reload (optional)

For fast UI work, run the Vite dev server on your machine instead of the container. It forwards `/api` to the backend on port 8000:

```powershell
Set-Location frontend
npm run dev
```

Open <http://localhost:5173>. Edits to files in `src/` appear in the browser immediately. Stop with `Ctrl+C`.

## 8. Stop everything

```powershell
docker compose down
```

Containers are removed; data is kept in the `ooad_db_data` Docker volume.

> **Warning:** `docker compose down -v` also deletes the volume and every row in the database. Use it only when you deliberately want an empty database.
