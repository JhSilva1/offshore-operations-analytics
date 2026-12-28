# Project status

Last updated: 2026-12-23

## Current phase

**Phase 7 - Evolution done** (2026-12-28). Phase 8 is optional: it starts only with the owner's decision and an approved plan.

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
| 2026-12-16 | Step 4.1 - Sign-in: Argon2, JWT in httpOnly cookie, lockout, rate limit, audit (ADR-0009) | `pytest` 66 passed on Windows; 5 demo accounts created; Swagger Authorize worked; 6th wrong login in a minute got 429; commit `223d4ea`; CI green |
| 2026-12-16 | Step 4.2 - Permissions per endpoint, user administration, audit of changes, database role `ooad_api` (ADR-0010) | `pytest` 107 passed on Windows; `0004 (head)`; API connected as `ooad_api` (`pg_stat_activity`); `DELETE` as `ooad_api` refused with "permission denied"; Swagger: admin 200 on `/users`; commit `120d578`; CI green |
| 2026-12-16 | Step 4.3 - Dashboard API on the KPI reference queries | `pytest` 128 passed on Windows; Swagger `/dashboard/kpis` for 2025-12-01 to 2026-12-01 returned the catalog values; as `demo.viewer` the two cost cards were restricted; commit `aa561dd`; CI green |
| 2026-12-16 | Step 4.4 - Fleet API: list, detail, create, update, CSV export | Swagger: Viewer got 403 on `PATCH /vessels/SIM-PSV-03`, Operations Manager got 200; `audit_logs` showed each status change before and after; CSV export downloaded 24 vessels; commit `2c9ea8b`; CI green |
| 2026-12-16 | Step 4.5 - Equipment API: list, detail with health, readings, CSV; database sessions in UTC | `pytest` 185 passed on Windows; Swagger checks done; commit `a684646`; CI green |
| 2026-12-16 | Step 4.6 - Maintenance API: orders, workflow, reliability by equipment, CSV; migration `0005` | `pytest` 219 passed in `backend/` and 77 in `pipelines/` on Windows; `alembic current` showed `0005 (head)` after rebuilding the `migrate` image; Swagger: overdue list, `POST` opened `SIM-MO-A00001` (201), `PATCH` to `in_progress` and `completed`, then 422 on the completed order; commit `2dc726c`; CI green |
| 2026-12-16 | Step 4.7 - Fuel and costs API: summaries, daily and monthly series, breakdowns by mode, category, vessel and cost center, budget variance, CSV | `pytest` 254 passed in `backend/` and 86 in `pipelines/` on Windows; Swagger values confirmed by the owner (fuel, CO2, total cost and budget variance equal the catalog; Viewer 403 on costs); commit `a8c334e`; CI green |
| 2026-12-16 | Step 4.8 - Frontend shell: sign-in page, protected routes, menu by role, shared loading, empty, error and no-access states | `npm test` 25 passed and `npm run build` OK on Windows; commit `37d92d1` pushed |
| 2026-12-16 | Contributor rules and commands moved to `docs/development-guide.md` | Owner decision in chat; commit `57fce5a` |
| 2026-12-16 | Step 4.9 - Executive dashboard page: KPI cards, monthly charts, vessel comparison, filters in the address | `npm test` 43 passed and `npm run build` OK on Windows; Viewer view checked in the browser (cost chart and cost columns restricted); commit `4529971`; CI green |
| 2026-12-16 | Step 4.10a - Fleet pages: list with filters, sort, pages and CSV; vessel detail; create and edit form | `npm test` 61 passed after the test-timing fix (slow first run on Windows); browser checks done; commit `e2ff54d`; CI green |
| 2026-12-16 | Step 4.10b - Equipment pages: list with filters and CSV; detail with health, simulated ranges and sensor reading charts | `npm test` 69 passed on Windows; browser checks confirmed by the owner; commit `7eab92f`; CI green |
| 2026-12-16 | Step 4.11a - Maintenance pages: orders with filters, workflow buttons, order form, reliability | `npm test` 83 passed on Windows; browser checks confirmed by the owner; commit `f95cc43`; CI green |
| 2026-12-16 | Step 4.11b - Fuel and cost pages: cards, fuel trend, consumption by mode, records; cost against budget, cost splits and ledger | `npm test` 91 passed on Windows; browser checks confirmed by the owner, Viewer included; commit `6ca0b0b` |
| 2026-12-17 | Fix: a fleet test raced the vessel detail request after creating a vessel (CI #30 red) | Detail request mocked; `npm test` 91 passed on Windows; commit `17f9c64`; CI #31 green |
| 2026-12-17 | Step 4.12 - MVP acceptance: Swagger examples for the update bodies, CI gate for 80% coverage of `app/domain` by unit tests alone, READMEs with screenshots, install guide reordered | Commit `64a8de8`; CI #32 green (all 5 jobs, Gitleaks included; `app/domain` 100% from 77 unit tests); `.env` not tracked |
| 2026-12-17 | Clean install on Windows 11 in `C:\dev\ooad-check` with its own Compose project and volume, following `docs/installation.md` | `alembic downgrade base` then `upgrade head` without errors, `0005 (head)`; generator same row counts for seed 42; ETL read 91,424, accepted 91,105, rejected 129, second run 0 inserted and 0 updated (generated cost lines replaced, as designed); quality report lists every rule with its action and rows; 5 demo accounts; 3 containers healthy; owner confirmed in the browser the 8 dashboard cards equal the catalog for Dec 2025 to Nov 2026, the filters change the results, the 6 modules open, Viewer gets 403 on `PATCH /vessels/SIM-PSV-03`, the sixth sign-in attempt in a minute gets 429. Found: step 4 started the backend before its database role existed; fixed in the guide |
| 2026-12-17 | **Phase 4 done** - gate met: every item of the MVP acceptance checklist in `ROADMAP.md` | Steps 4.1 to 4.12 above |
| 2026-12-17 | Phase 5 plan approved: 5 steps; decisions D12 (star schema as views), D13 (Power BI Desktop, Import, PBIP), D14 (read-only role `ooad_readonly`), D15 (API keeps the reference queries) - ADR-0011 | Owner approval in chat; CI green on `897b8d3` |
| 2026-12-18 | Step 5.1 - Star schema views (migration `0006`, 4 dimensions and 5 facts) and read-only role `ooad_readonly`; KPI reconciliation tests (planned as 5.2) included | Windows: backend 278 passed, pipelines 159 passed (73 star schema tests); `0006 (head)`, downgrade to 0005 and back, `ooad_readonly` reads `fact_fuel` (9410 rows) and is refused on `users` (confirmed by the owner); commit `d194835`; CI green |
| 2026-12-18 | Power BI Desktop connected as `ooad_readonly` (Import, no SSL locally): the navigator lists only the 9 star views; saved as PBIP in `analytics/powerbi/`, imported data kept out of Git | Screenshots of the navigator and the project folder; commit `04d8df9` |
| 2026-12-18 | Step 5.3 - Power BI model: date table, 15 relationships, 12 measures; automatic date tables and relationship auto-detection off | DAX query view: the 8 KPIs equal the API for Dec 2025 to Nov 2026 (fleet), March 2026 (fleet) and SIM-PSV-02 (confirmed by the owner); commit `3c10186` |
| 2026-12-18 | Executive page built in Power BI Desktop, then laid out on a grid in the report files (titles, monthly sort) | Screenshot: cards 54.5% / $168.74M / -0.34% / 61,253.008 / 166,920.6 / 9,410.1 / 42.2 / 85.5%; commits `058647b`, `ea666dc` |
| 2026-12-18 | Step 5.4 - Report pages Fuel & CO2, Maintenance & reliability and Cost vs budget, plus 3 fuel measures (port hours excluded, as in `fuel_consumption.sql`) | Screenshots: 112,804.5 h at sea and 0.5117 m3/h; actual cost of vessels $168,449,068.23, budget $169,019,000.00, variance -0.34%; 45 failures; commits `9f960e7`, `ed92098` |
| 2026-12-18 | **Phase 5 done** - gate met: 5 facts and 4 dimensions as views; every Power BI KPI equals the API for the default period, one month and one vessel | Steps 5.1 to 5.4 above; README with the 4 report pages |
| 2026-12-18 | Phase 6 plan approved: 8 steps; decisions D16 (statistical anomaly detection), D17 (configurable LLM, local Ollama by default), D18 (fixed read-only tools), D19 (numbers never from the LLM), D20 (audit and rate limit) - ADR-0012 | Owner approval in chat; local LLM first, hosted free tiers as alternatives |
| 2026-12-23 | Step 6.4 - Six read-only tools with citations in a `READ ONLY` transaction; guardrails for write and SQL requests and unsupported numbers | Backend tests passed on Windows; commit `bbafca0`, CI #45 green |
| 2026-12-23 | Step 6.3 - LLM client (OpenAI-compatible), `LLM_*` settings, `FakeLlm`, `check-llm` | On Windows, inside the backend container with Ollama on the host: text reply in 30.2 s, tool request in 52.7 s with tool call `get_fleet_size`, "LLM check passed."; backend and frontend tests passed; commit `0d2ab11`, CI green |
| 2026-12-23 | Step 6.2 - Anomalies in the API (`GET /api/v1/equipment/{code}/anomalies`, `anomalies_last_30_days`) and on the equipment page | On Windows: backend `pytest` 280 passed; frontend 93 passed (the sign-in test timed out once under the full run and passed alone; its wait is longer in 6.3); red rings shown for SIM-PSV-01-ME2; commit `04c5e0e`, CI green |
| 2026-12-23 | Local model for the assistant: Ollama with `qwen3:4b` (2.5 GB, CPU) on the owner's Ryzen 5 4600G with 16 GB and integrated graphics | `ollama run qwen3:4b` answered on Windows |
| 2026-12-28 | **Phase 7 done** - gate met: missions, alerts, HSE and audit pages navigable and tested (backend, frontend, pipelines and CI green at every step); advanced reports: CSV for missions, alerts, HSE events and the audit log, and the Power BI page "Missions & HSE" | ADR-0013; README with the new pages |
| 2026-12-28 | Step 7.8b - Power BI page "Missions & HSE": 3 tables, 6 relationships, 13 measures | In Power BI Desktop the DAX query gave 427, 23.0%, 7.6 h, 4.48%, 2,223,600 h, 2.16, 0.90 and 16.46 for Dec 2025 to Nov 2026, the expected values; the page showed the same; commit `2b8e457`, CI green |
| 2026-12-28 | Step 7.8a - Star views `fact_mission`, `fact_hse_event`, `fact_hse_hours` (migration `0011`), equal to the reference queries; alerts CSV export | Owner ran the migration and the backend, star schema and frontend tests; commit `7c894c8`, CI green |
| 2026-12-28 | Step 7.7 - HSE rates (reference queries `hse_rates`, `hse_monthly`, `hse_by_vessel`), HSE API and page, permission `hse:read` (migration `0010`) | Owner ran the migration, the backend, KPI reference and frontend tests and checked the page (TRIR 2.16 for Dec 2025 to Nov 2026); commit `698f1b5`, CI green |
| 2026-12-28 | Step 7.6 - HSE data: migration `0009`, generator (own stream; the 9 other files byte-identical), ETL | On Windows: migration `0008 -> 0009`; ETL inserted 288 worked-hours rows and 1,065 events, every other table unchanged; backend 413 passed; pipelines 197 passed; commit `6252165`, CI green |
| 2026-12-28 | Step 7.5 - Audit log API and page (`audit:read`): filters, labels and links, CSV export (audited); the trail stays append-only | Owner checked the page as administrator (alert acknowledgements and resolutions listed with the note); commit `4162826`, CI green |
| 2026-12-28 | Step 7.4 - Alerts API and page: list, summary, acknowledge and resolve (audited, 409 when repeated), count in the menu; budget amounts hidden without `costs:read` | Owner acknowledged and resolved alerts as the maintenance analyst and checked the viewer sees no buttons and no amounts; commit `eca6888`, CI green |
| 2026-12-28 | Step 7.3 - Alert rules (`python -m ooad_pipelines.alerts`), migration `0008` | On Windows: backend 400 passed, pipelines 191 passed; first run raised 103 alerts (68 anomaly episodes with 12 open, 18 budget overruns, 16 overdue orders, 1 failed machine), the second raised 0; commit `c9c9156`, CI green |
| 2026-12-28 | Step 7.2 - Missions pages: list, detail, timeline (Gantt) and performance; open missions past their plan no longer stretched to today in the timeline | Owner checked the pages in the browser (timeline of January 2026 shown); commit `e887b74`, CI #52 green |
| 2026-12-23 | Step 7.1 - Missions API, read only (list, detail, performance KPIs, timeline, CSV) and reference queries `mission_performance.sql`, `missions_by_type.sql` | On Windows the owner ran the backend and KPI reference tests and checked `GET /api/v1/missions/performance` for 2026 in Swagger (expected 393 completed, 22.9% on time on seed 42); all passed; commit `d121a1c`, CI green |
| 2026-12-23 | Phase 7 plan approved: 8 steps; decisions D21 (missions read only in the API, they come from the pipeline), D22 (alerts raised by a command run after the ETL, no scheduler in the API), D23 (advanced reports: CSV exports plus a Power BI page for missions and HSE) | Owner approval in chat |
| 2026-12-23 | **Phase 6 done** - gate met: the assistant answered the 7 sample questions citing period and source, each with every item of its reference (7 of 7, `qwen3:4b-instruct` on CPU, 19 to 116 s); refusal of free SQL and writes proven by the tests in CI | `docs/assistant-acceptance.md`; GIF in the README |
| 2026-12-23 | Step 6.8 - Acceptance report (`app.cli sample-questions` with a reference per question) | First run 7 of 7 by the first rule, but review found 3 wrong or incomplete answers; fixed (6.8b); second run: 3 questions failed with HTTP 500 from Ollama (memory), third run 7 of 7 with the reference check; commit `8fd010d` |
| 2026-12-23 | Step 6.7 - Executive summary (`POST /api/v1/assistant/summary`, dashboard panel); nginx waits 600 s on `/api/v1/assistant/` | On Windows: the first try answered 504 (nginx 60 s), fixed by 6.7b; the summary then worked on the dashboard; tests passed; commit `9d7d6ed`, CI green |
| 2026-12-23 | Step 6.6 - Assistant page in the portal | On Windows with `qwen3:4b-instruct`: "What was fleet utilization in March 2026?" answered 55.5% in 39.2 s, source Dashboard KPIs Mar 1 - Mar 31, 2026; commit `b7c4c65`, CI green |
| 2026-12-23 | Step 6.5 - `POST /api/v1/assistant/ask`, status, audit, rate limit, `app.cli ask` | On Windows with `qwen3:4b-instruct`: "Which vessel burned the most fuel from Dec 2025 to Nov 2026?" answered in 81.7 s, SIM-AHTS-04 with 4,666.563 m3, period 2025-12-01 to 2026-12-01, cited `fuel_by_vessel`; commit `f6108eb`, CI green |
| 2026-12-23 | Local model changed to `qwen3:4b-instruct` (no thinking phase) | With `qwen3:4b` the assistant timed out at 120 s and 300 s, then answered nothing after 100 s with the reply capped (thinking used the budget); `qwen3:4b-instruct` answered "Which vessel burned the most fuel..." in 84.8 s with `fuel_by_vessel` and its citation |
| 2026-12-18 | Step 6.1 - Statistical anomaly detection: `ooad_pipelines.anomalies`, table `equipment_anomalies` (migration `0007`), report against the answer key | On Windows: `alembic current` showed `0007 (head)`; backend `pytest` 278 passed; pipelines `pytest` 179 passed; the command stored 1,059 flags, precision 0.8829, 72 of 73 drift episodes found with a median 4.8 days of warning, 282 of 307 spikes; commit `640141c`, CI green |

## In progress

Nothing.

## Next steps

1. Owner's decision: phase 8 (end-to-end tests, security review, demo video, optional Azure deployment only if costs are approved), or stop here.

## Pending decisions

None.

## Known issues

- Lesson learned (2026-12-16): a green CI that only *builds* images did not catch a broken runtime. The Docker job now also runs a smoke test inside each image, and Dependabot no longer proposes Python minor or Node major upgrades.

- On the owner's machine, Windows does not allow binding port 5432, so `.env` uses `POSTGRES_HOST_PORT=5433`.
- The official PostgreSQL image creates `ooad_app` as a superuser. Since step 4.2 only migrations, the ETL, admin commands and tests use it; the API runs as `ooad_api` (ADR-0010).
- `btree_gist` must be allow-listed on Azure Database for PostgreSQL before migrations run there (phase 8).
- Pytest shows deprecation warnings that come from dependencies: the Starlette test client using `httpx`, and slowapi 0.1.10 calling `asyncio.iscoroutinefunction`, which Python 3.16 removes. Nothing breaks on Python 3.14; slowapi must be updated or replaced before any move to 3.16.

## Commands

See `docs/installation.md`. Short version, from the repository root:

```powershell
docker compose up -d --build   # start db + backend + frontend (http://localhost:8080)
docker compose run --rm --build migrate   # apply migrations as the owner role (up to 0006)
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
