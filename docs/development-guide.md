# Development guide

How to work in this repository: process rules, constraints that every change must respect,
where things are and the everyday commands. Read `PROJECT_CONTEXT.md` and `PROJECT_STATUS.md`
before proposing a change.

## Project in one line

Offshore Operations Analytics Dashboard (OOAD): a solo portfolio project with 100% simulated data.

## Working rules

1. Work in small, verifiable steps; never change the whole system at once.
2. Each step states its goal and lists the files it creates or changes.
3. Commands must work on Windows PowerShell, with the folder to run them from.
4. Read a file before overwriting it. Preserve what already works.
5. No fake implementations presented as finished. Label mocks and temporary code explicitly.
6. Destructive operations (dropping data, deleting files, rewriting history) need the owner's approval first.
7. Paid services (cloud resources, paid LLM APIs) need the owner's approval first.
8. Keep code and documentation in sync in the same commit.
9. Use Conventional Commits (`feat:`, `fix:`, `chore:`, `docs:`, `test:`, `refactor:`).
10. Record relevant architectural decisions in `docs/decisions/` (ADR format).
11. State limitations, risks and pending work at the end of each step (`PROJECT_STATUS.md`).
12. Never claim a feature works without command output or reproducible test steps.

## Hard constraints

- All data is fictitious. Vessel and equipment codes start with `SIM-`.
- Never present simulated values as official industry parameters.
- Never commit secrets. `.env` is ignored; `.env.example` holds names only.
- KPIs are calculated in the backend or the database, never by an LLM.
- The AI assistant uses predefined read-only tools. No arbitrary SQL, no writes, no autonomous decisions.
- Money is `NUMERIC(14,2)`, never float. Units go in column names (`fuel_consumed_m3`).
- Every new table or column: change the model, generate a migration with `--autogenerate`, review it by hand, regenerate the data dictionary. Reference data goes in its own data migration.
- Business rules that must hold for every row live in the schema (ADR-0007) and get a test in `tests/integration/test_schema.py`.
- Generated data must stay reproducible: same seed, same bytes. Simulated parameters live in `pipelines/ooad_pipelines/generators/catalog.py` and are explained in `docs/simulation-assumptions.md`; reference codes there must match migration `0003` (a test checks this).
- The ETL fixes a value only when the result is certain; otherwise it rejects the row and logs why (`docs/etl.md`). Loads are idempotent upserts in one transaction (ADR-0008); it never deletes rows except generated cost lines it replaces.
- A KPI has one definition: the reference query in `analytics/sql/kpi/`. Changing a formula means changing the query, `docs/kpi-catalog.md` and `test_kpi_reference.py` together. API and Power BI must return the same value as the query.
- Authentication follows ADR-0009: never return the token to the web app in a body or store it in `localStorage`; refused sign-ins always get the same 401 message; passwords only as Argon2 hashes; tests use their own random `JWT_SECRET_KEY` (`backend/tests/conftest.py`).
- Every endpoint uses `require_permission(...)` unless it is listed as public or signed-in only in `tests/api/test_route_permissions.py`; new routers go in `ROUTERS` in `app/main.py`. A migration that adds a table the API must write also grants that write to `ooad_api` (never `DELETE` without a decision).
- Dashboard, reliability, fuel and cost numbers come only from the reference queries (`app/db/reference_queries.py` runs `analytics/sql/kpi/*.sql`); never re-implement a KPI formula in Python or TypeScript. Card definitions are in `app/domain/kpi.py`. The backend image gets `analytics/sql` through the named build context `analytics`.
- New list and write endpoints follow `docs/api-conventions.md`: `Page[...]` with `Paging`, `parse_sort` with an allow-list, `like_pattern` for search, `csv_safe` for exports, codes in URLs, no delete, audit on every write and export.
- Database sessions run in UTC (`CONNECT_ARGS` in `app/db/session.py`); test engines use the same arguments. Never expose `equipment_readings.injected_anomaly` through the API.
- The frontend calls only relative `/api/v1/...` URLs; never hard-code `http://localhost:8000` in frontend code.
- UI text is in English; colors come from the `@theme` tokens in `frontend/src/index.css`.
- Frontend API calls go through `apiRequest()` (`frontend/src/lib/api.ts`) with TanStack Query; pages show `LoadingState`, `EmptyState` and `ErrorState` (`frontend/src/components/ui/states.tsx`). A page needs `RequirePermission` with the same permission its API checks; hiding a menu item is never the only protection. The session lives only in the httpOnly cookie.
- The frontend shows KPI values as the API sends them (`formatDecimal` and the other helpers in `frontend/src/features/dashboard/format.ts` only format). Chart colors come from the `--color-series-*` tokens; one y-axis per chart; every chart has a table view.
- List pages keep filters, sort and page in the address (`useListParams`) and use `Pagination`, `SortHeader` and `StatusBadge`. Forms check the API's limits before sending, show the API's field errors (`ApiError.fields`) next to the fields, and a `PATCH` sends only the fields that changed. Search boxes use `SearchField`.
- Dates are shown in UTC with the `lib/dates.ts` helpers. Equipment ranges are simulated: the pages say so, and a reading outside them is a warning, not a diagnosis. `flagOf` in `features/equipment/model.ts` repeats the rule of `app/domain/equipment.py` for each point of a chart; change both together.
- Report pages take the period and vessel from `usePeriodParams` with `PeriodFilters`, show headline numbers in `StatCard` and splits in `ShareTable`.
- `TRANSITIONS` in `features/maintenance/model.ts` repeats the order workflow of `app/domain/maintenance.py` to show only the allowed buttons; change both together. An action that cannot be undone (cancelling an order) asks to confirm first.

## Where things are

- Architecture: `docs/architecture.md`
- Decisions: `docs/decisions/`
- Current phase, pending work and commands: `PROJECT_STATUS.md`
- What the simulated data contains and why: `docs/simulation-assumptions.md`
- How the ETL cleans and loads it: `docs/etl.md`
- KPI definitions and reference SQL: `docs/kpi-catalog.md`, `analytics/sql/kpi/`
- Phases and gates: `ROADMAP.md`

## Commands

Run from the repository root in PowerShell. Full guide: `docs/installation.md`.

```powershell
docker compose up -d --build   # start PostgreSQL and the backend
docker compose ps              # both must be "healthy"
docker compose down            # stop, keeps data (never add -v without asking)
```

Backend, from `backend/`:

```powershell
uv sync                 # install locked dependencies
uv run ruff check .     # lint
uv run ruff format .    # format
uv run pytest           # tests (integration tests need the db running)
uv run alembic upgrade head                    # apply migrations (outside Docker)
uv run alembic revision --autogenerate --rev-id 0006 -m "..."  # next migration; ids are sequential
uv run python -m app.db.data_dictionary         # regenerate docs/data-dictionary.md
uv run python -m app.cli create-user --email ... --name "..." --role Viewer   # asks for the password
uv run python -m app.cli create-demo-users      # one demo account per role (DEMO_USERS_PASSWORD)
```

Pipelines (generator), from `pipelines/`:

```powershell
uv sync                                      # install locked dependencies
uv run ruff check .                          # lint
uv run pytest                                # generator tests (no database needed)
uv run python -m ooad_pipelines.generate --seed 42   # write simulated CSV files to data/raw/
uv run python -m ooad_pipelines.etl --dry-run        # validate and write the quality report only
uv run python -m ooad_pipelines.etl                  # load data/raw/ into the database in .env
uv run python -m ooad_pipelines.kpi                  # run the KPI reference queries (read-only)
uv run python -m ooad_pipelines.anomalies            # flag sensor anomalies, store them, write the report
uv run python -m ooad_pipelines.alerts               # raise and resolve alerts (docs/alerts.md)
```

Frontend, from `frontend/`:

```powershell
npm ci                # install locked dependencies
npm run typecheck     # TypeScript
npm test              # Vitest
npm run build         # production bundle
npm run dev           # dev server on http://localhost:5173 (proxies /api to :8000)
```

Web portal in Docker: http://localhost:8080

Inside Docker: `docker compose run --rm --build migrate` (owner role; `--build` because `up --build` does not rebuild this one-off service). The API container runs as `ooad_api` and cannot migrate (ADR-0010).
Never run migration tests against the `ooad` database; they use the disposable `ooad_test`.

CI: `.github/workflows/ci.yml`. Every change must keep all five jobs green. Do not weaken CI (skipping tests, removing `REQUIRE_DATABASE`, ignoring Gitleaks findings) to make a build pass.

API docs: http://localhost:8000/docs · Health: http://localhost:8000/api/v1/health
