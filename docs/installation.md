# Installation guide (Windows)

Last reviewed: 2026-12-17 · Covers: the MVP (phase 4)

Follow the steps in order on a new machine: they take you from an empty folder to the web portal
with the simulated data and the demo accounts. Commands are for Windows PowerShell; each block
says which folder to run it from.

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

## 2. Get the code

```powershell
New-Item -ItemType Directory -Force C:\dev
Set-Location C:\dev
git clone https://github.com/JhSilva1/offshore-operations-analytics.git
Set-Location offshore-operations-analytics
```

## 3. Configure environment variables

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
- `DEMO_USERS_PASSWORD`: a password of your choice with at least 12 characters, for the demo accounts (step 8).
- `POSTGRES_API_PASSWORD`: another value from the command above, for the API's database role (step 6).
- `POSTGRES_READONLY_PASSWORD`: only for Power BI (phase 5). Set it when you get there: [bi.md](bi.md#read-only-role-for-power-bi).

`.env` is listed in `.gitignore` and must never be committed.

If port 5432 is taken on Windows (another PostgreSQL, or a port reserved by Windows), set `POSTGRES_HOST_PORT=5433` in `.env`.

Steps 7, 8 and 10 run tools on this computer, outside Docker. They use `POSTGRES_HOST=localhost` and `POSTGRES_PORT` from `.env`; if you changed `POSTGRES_HOST_PORT`, set `POSTGRES_PORT` to the same value.

## 4. Start the database

Start only the database for now:

```powershell
docker compose up -d db
docker compose ps
```

Wait until the `STATUS` column of `ooad-db` shows `(healthy)`. Run `docker compose ps` again if it still shows `(health: starting)`.

Do not start everything yet: the backend can only connect after steps 5 and 6, so a plain
`docker compose up -d` here leaves `ooad-backend` unhealthy and `ooad-frontend` not started.

### Check the connection

```powershell
docker compose exec db psql -U ooad_app -d ooad -c "SELECT version();"
```

Expected: one row starting with `PostgreSQL 18.`

## 5. Apply database migrations

Migrations create and change the database structure. They run as the owner role
(`POSTGRES_USER`), in a one-off container. Run them after the first start and after every pull
that adds files to `backend/migrations/versions/`:

```powershell
docker compose run --rm --build migrate
docker compose run --rm migrate alembic current
```

`alembic current` must show the newest revision followed by `(head)`.

Keep `--build` in the first command. `migrate` is a one-off service, so
`docker compose up -d --build` does not rebuild its image. Without `--build`, an old image runs
the old migration files and stops at an older revision.

## 6. Enable the API database role

The running API does not use the owner role. It connects as `ooad_api`, which can read every
table but write only where the MVP needs it, and can never delete or change the schema
(ADR-0010). Once, after the first migration run, and again whenever you change
`POSTGRES_API_PASSWORD` in `.env`:

```powershell
docker compose run --rm migrate python -m app.cli set-api-db-password
```

## 7. Load the simulated data

Generate the data from the `pipelines` folder (no database needed):

```powershell
Set-Location pipelines
uv sync
uv run python -m ooad_pipelines.generate --seed 42
Set-Location ..
```

The CSV files, `injected_issues.csv` and `manifest.json` go to `data/raw/`, which git ignores. Running it again with the same seed overwrites them with identical files. What the data contains: [simulation-assumptions.md](simulation-assumptions.md).

Then load it into the database (running, with migrations applied), from the `pipelines` folder:

```powershell
Set-Location pipelines
uv run python -m ooad_pipelines.etl
Set-Location ..
```

The quality report goes to `data/processed/quality_report.md`. Running the ETL again changes nothing. Details: [etl.md](etl.md).

Then flag the anomalies in the sensor readings, from the `pipelines` folder:

```powershell
Set-Location pipelines
uv run python -m ooad_pipelines.anomalies
Set-Location ..
```

It prints how many readings were flagged and how many planted anomalies were found, and writes `data/processed/anomaly_report.md`. Run it again after each ETL load. Details: [anomaly-detection.md](anomaly-detection.md).

## 8. Create the demo accounts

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

## 9. Start the API and the web portal

```powershell
docker compose up -d --build
docker compose ps
```

Wait until `ooad-db`, `ooad-backend` and `ooad-frontend` all show `(healthy)`. Then open:

- Web portal: <http://localhost:8080> - sign in with a demo account from step 8 (the password is `DEMO_USERS_PASSWORD` from `.env`)
- Health check: <http://localhost:8000/api/v1/health> - expected `{"status":"ok","database":"ok"}`
- Interactive API docs (Swagger): <http://localhost:8000/docs>

If `ooad-backend` stays unhealthy, run `docker compose logs backend`. "password authentication
failed for user ooad_api" means the role password was not set yet: run the
`set-api-db-password` command above, then `docker compose up -d`.

After changing code, rebuild only what changed: `docker compose up -d --build backend` or `docker compose up -d --build frontend`.

In Docker, the browser calls the API through nginx on port 8080 (`/api/...`), so it never talks to port 8000 directly. See [ADR-0006](decisions/ADR-0006-same-origin-api-proxy.md).

### What to look at

| Account | What it shows |
| --- | --- |
| `demo.admin@ooad.example` | Everything, including costs and the forms to create and edit vessels and maintenance orders |
| `demo.operations@ooad.example` | Everything; edits vessels; CSV exports |
| `demo.maintenance@ooad.example` | Everything; opens and moves maintenance orders; CSV exports |
| `demo.analyst@ooad.example` | Everything, read-only, with CSV exports |
| `demo.viewer@ooad.example` | Read-only, without costs and without CSV exports: the Costs page says it needs `costs:read` |

With the seed-42 data and the period December 2025 to November 2026 (the default in December
2026; pick those months later on), the dashboard cards match the values in
[kpi-catalog.md](kpi-catalog.md). The System status page must show API
`online` and Database `connected`.

To try the API directly: open <http://localhost:8000/docs>, click **Authorize**, enter a demo
e-mail as `username` and the password, then call `GET /api/v1/auth/me`.

## 10. Run the tests (outside Docker)

From the `backend` folder, with the database running:

```powershell
Set-Location backend
uv sync
uv run ruff check .
uv run pytest
uv run pytest tests/unit -q --cov=app/domain --cov-fail-under=80
Set-Location ..
```

The last command checks that the unit tests alone cover at least 80% of the business rules in
`app/domain`. Integration tests are skipped automatically when PostgreSQL is not reachable.

Frontend, from the `frontend` folder:

```powershell
Set-Location frontend
npm ci
npm run typecheck
npm test
npm run build
Set-Location ..
```

Pipelines, from the `pipelines` folder:

```powershell
Set-Location pipelines
uv run pytest
Set-Location ..
```

Details: [testing.md](testing.md).

## 11. Frontend with hot reload (optional)

For fast UI work, run the Vite dev server on your machine instead of the container. It forwards `/api` to the backend on port 8000:

```powershell
Set-Location frontend
npm run dev
```

Open <http://localhost:5173>. Edits to files in `src/` appear in the browser immediately. Stop with `Ctrl+C`.

## 12. Assistant (optional)

The assistant of phase 6 needs a chat model. It is off until `LLM_BASE_URL` is set in `.env`. The free local option is Ollama with `qwen3:4b-instruct`; the steps, the settings for the API in Docker and the check command are in [assistant.md](assistant.md).

## 13. Stop everything

```powershell
docker compose down
```

Containers are removed; data is kept in the `ooad_db_data` Docker volume.

> **Warning:** `docker compose down -v` also deletes the volume and every row in the database. Use it only when you deliberately want an empty database.
