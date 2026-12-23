# Testing guide

Last reviewed: 2026-12-16

## Test layers (backend)

| Folder | What it tests | Needs PostgreSQL? |
| --- | --- | --- |
| `backend/tests/unit/` | Pure logic and project rules (e.g. migration history has one head), the LLM client against a fake HTTP server (`test_llm_client.py`: no model, no network), and the assistant's guardrails (`test_assistant_guardrails.py`: write and SQL requests refused, invented numbers caught, closed tool list) | No |
| `backend/tests/api/` | HTTP endpoints with the database replaced by fakes; `test_route_permissions.py` checks that every endpoint is public on purpose or protected | No |
| `backend/tests/integration/` | Real database: connection, migrations up and down, schema rules (`test_schema.py`), sign-in API (`test_auth_api.py`), access per role (`test_permissions.py`), rights of the `ooad_api` database role (`test_api_db_role.py`), rights of the `ooad_readonly` role for Power BI and the list of star views (`test_readonly_db_role.py`), dashboard equal to the reference SQL (`test_dashboard_api.py`), fleet module (`test_fleet_api.py`), equipment module (`test_equipment_api.py`), maintenance module (`test_maintenance_api.py`), fuel module (`test_fuel_api.py`), costs module (`test_costs_api.py`), assistant tools equal to the dashboard API, permissions and read-only stop (`test_assistant_tools.py`), assistant endpoint with a scripted model: refusals before the model, tool loop, citations, number check and template, errors, audit, rate limit; executive summary: template without a model, model text kept only when its numbers check, template when the model fails, cost hidden from Viewer (`test_assistant_api.py`) | Yes |

Tests sign tokens with a random key of their own (`backend/tests/conftest.py`), so they never use the `JWT_SECRET_KEY` from `.env`.

`test_auth_api.py` covers: the session cookie flags, cookie and bearer access to `/auth/me`, the same 401 for a wrong password and an unknown e-mail, lockout after 5 wrong passwords and its expiry after 15 minutes, 429 on the sixth attempt in a minute, inactive users and expired tokens, logout, audit rows, user creation rules and the demo accounts.

Integration tests are marked `integration` and are **skipped automatically** when PostgreSQL is not reachable, so `pytest` never fails just because Docker is off.

## Running the tests (PowerShell)

From the `backend` folder, with `docker compose up -d db` running and `.env` set with `POSTGRES_HOST=localhost` and `POSTGRES_PORT` equal to `POSTGRES_HOST_PORT`:

```powershell
uv run ruff check .                 # lint
uv run ruff format --check .        # formatting
uv run pytest                       # all tests
uv run pytest -m "not integration"  # only tests that do not need the database
uv run pytest --cov=app             # with coverage report
```

Coverage gate of the business rules (MVP criterion: at least 80% of `app/domain`, from the fast
unit tests alone; CI runs the same command):

```powershell
uv run pytest tests/unit -q --cov=app/domain --cov-report=term --cov-fail-under=80
```

## Frontend tests

| Command (from `frontend/`) | What it checks |
| --- | --- |
| `npm run typecheck` | TypeScript types (`tsc --noEmit`) |
| `npm test` | Component tests with Vitest and Testing Library, `fetch` replaced by fakes |
| `npm run build` | Type check + production bundle |

Component tests (`frontend/tests/`, 99 tests) cover:

- the System status card: healthy, database unavailable (HTTP 503) and API unreachable;
- sign-in: redirect to the sign-in page and back, wrong password (lockout text), too many attempts (429), demo account list, sign-out, API down;
- the layout: menu items per role, the current page marked, `No access` for a page the role cannot open, page not found, the small-screen menu, the simulated-data notice;
- the HTTP client: error messages from the API's `detail`, field errors, network failure, and the user being signed out locally when any request answers 401;
- the executive dashboard: cards with the API's exact values, the period sent to the API, a backwards range refused before any request, the vessel filter, cost restriction for Viewer, table sorting, the monthly table, the API's 422 message, the summary of the period on request (model or fixed sentences, for the period and vessel shown);
- number formats and period rules (`format.test.ts`);
- the fleet pages: list with filters, server sort, pages and role-based buttons; detail; the vessel form (checks before sending, create, edit sending only changed fields, 409 and 422 from the API, Viewer kept out); the form rules (`fleet-model.test.ts`);
- the fuel and cost pages: figures equal to the API's, daily or monthly trend by period length, records and ledger with their filters, price, cost and CSV only for the right roles, Viewer kept out of costs;
- the maintenance pages: orders list with the equipment and overdue filters; the workflow (start, complete with downtime and costs, cancel with confirmation, the API's rule message); read-only view for Viewer; the order form (failure mode rule, prefilled equipment, Viewer kept out); reliability; the form rules;
- the equipment pages: list with links, status and past-due maintenance; filters from the address; detail with health, the reading window sent to the API and changed by the buttons; anomaly flags for the same window, and the readings still shown when the flags fail; no readings; unknown code; the range check rule and window bounds;
- the assistant page: a question sent and its answer shown with the source period (exclusive end shown as the last day) and the tools called with refusals; a refusal and a template answer explained, newest first; a sample question in one click; the assistant off (status) and a 503 from the model.

`tests/helpers.tsx` replaces `fetch` with fake API answers per `METHOD /path`. `tests/setup.ts` gives charts a fixed size (jsdom has no layout) and lets `findBy` and `waitFor` wait up to 5 s (each test may take up to 15 s, `vite.config.ts`), so the tests pass on slower machines too. Wait for results with `findBy` or `waitFor`, not `expect.poll`: only the first two wrap React updates in `act`.

## Pipelines tests (generator and ETL)

From `pipelines/`. The load tests in `tests/integration/` need PostgreSQL (same `.env` as the backend) and are skipped when it is not reachable; the other tests need no database:

```powershell
uv run ruff check .
uv run ruff format --check .
uv run pytest
```

| File | What it checks |
| --- | --- |
| `test_determinism.py` | Same seed gives byte-identical files; another seed gives other data; `manifest.json` lists every file with its row count; `--clean` writes no issue list |
| `test_catalog.py` | Codes and simulated ranges match migration `0003` |
| `test_coherence.py` | The tables agree with each other and with the database rules: no overlapping missions, nothing during dry dock or lay-up, 24 h per vessel-day, order dates in order, readings unique with run hours only going up, fuel and maintenance ledger lines equal their sources, budgets on day 1 |
| `test_quality_issues.py` | Every planted data problem is at the row and column `injected_issues.csv` says, at most one per row, and the counts match the manifest |
| `test_etl_transform.py` | ETL cleaning against the answer key: each planted problem gets the expected outcome, corrections restore the original value, clean files raise no issue, single rules (imputation, duplicate key, bad number, bad date, missing column) |
| `test_specs.py` | The ETL's allowed values match the database `CHECK` constraints in the backend models |
| `test_anomaly_detection.py` | Anomaly detection rules on small series (refuses the answer key, normal noise gives nothing, one bad sample is a spike on its sensor, slow wear is a drift found before it peaks, no score without history, one baseline per equipment), then the seed-42 data against the answer key: deterministic, drift episodes and spikes found, precision and false alarms within limits ([anomaly-detection.md](anomaly-detection.md)) |
| `integration/test_etl_load.py` | Load into the throwaway database `ooad_test_etl` (migrated with the backend's Alembic): row counts, a second run with 0 inserted and 0 updated, the `etl_runs` log, a failed run that writes nothing, manual cost lines untouched, fuel ledger against fuel records |
| `integration/test_kpi_reference.py` | Each query in `analytics/sql/kpi/` on the loaded database against a separate pandas/Decimal calculation, for the full year, one month and one vessel; every query file has a test |
| `integration/test_anomalies_load.py` | The anomaly command on the loaded database: flags stored with the detector version, a second run replaces them, a dry run stores nothing, no answer-key column in the table, every flag matches its reading, the API role can read but not delete |
| `integration/test_star_schema.py` | The star views (migration 0006) on the loaded database: every row reaches them, and each of the 8 dashboard KPIs added up from the views equals its reference query, for 4 periods and vessels, run as `ooad_readonly` in two time zones other than UTC ([bi.md](bi.md)) |

The coherence tests use the clean output (`--clean`); the other tests use the default output with planted problems.

## Throwaway test databases

Tests never change the development database `ooad`. They create databases next to it and drop them at the end:

| Database | Used by | What happens there |
| --- | --- | --- |
| `ooad_test_migrations` | `test_migrations.py` | `upgrade head`, `downgrade base`, `upgrade head` again |
| `ooad_test_schema` | `test_schema.py` (fixture `migrated_engine` in `conftest.py`) | Migrated once per test session; each test runs in a transaction that is rolled back |
| `ooad_test_etl` | `pipelines/tests/integration/` | Created and migrated once per session, loaded once by the ETL (fixture `loaded`), dropped at the end |

`test_schema.py` tries to break each business rule directly in PostgreSQL (simulated codes, overlapping missions, fuel hours, budget month, completed orders, e-mail case, audit trail) and expects the database to refuse. It also compares the models with the migrated schema, like `alembic check`.

## Data dictionary check

`tests/unit/test_data_dictionary.py` fails when `docs/data-dictionary.md` no longer matches the models. After changing a model, regenerate it from `backend/`:

```powershell
uv run python -m app.db.data_dictionary
```

## Continuous integration (GitHub Actions)

`.github/workflows/ci.yml` runs on every push to `main` and on every pull request. Five jobs run in parallel:

| Job | What it does |
| --- | --- |
| Backend - lint and tests | Ruff lint and format check; Pytest with coverage against a PostgreSQL 18 service container; unit tests alone must cover at least 80% of `app/domain` |
| Pipelines - generator and ETL tests | Ruff lint and format check; Pytest with a PostgreSQL 18 service (ETL load tests); runs the generator and an ETL dry run from the command line |
| Frontend - types, tests and build | `npm ci`, TypeScript check, Vitest, Vite production build |
| Docker images build | Builds the backend and frontend images, then runs a smoke test inside each one (backend: Python 3.14 and main imports as the non-root user; frontend: built files present) |
| Secret scan (Gitleaks) | Scans the full Git history for committed secrets |

In CI the variable `REQUIRE_DATABASE=1` is set, so a missing database makes the integration tests **fail** instead of being skipped. This guarantees that a green build really ran them.

Results: the **Actions** tab of the GitHub repository, and the CI badge at the top of the README.

Dependabot (`.github/dependabot.yml`) opens monthly pull requests for Python (backend and pipelines), npm, GitHub Actions and Docker base image updates. CI must pass before merging them.

## Known warnings

Deprecation warnings come from dependencies: the Starlette test client using `httpx`, and slowapi calling `asyncio.iscoroutinefunction` once per rate-limited endpoint (login, token, assistant question and summary). They do not affect results and will disappear when those libraries update.
