# Testing guide

Last reviewed: 2026-12-15

## Test layers (backend)

| Folder | What it tests | Needs PostgreSQL? |
| --- | --- | --- |
| `backend/tests/unit/` | Pure logic and project rules (e.g. migration history has one head) | No |
| `backend/tests/api/` | HTTP endpoints with the database replaced by fakes | No |
| `backend/tests/integration/` | Real database: connection, migrations up and down, schema rules (`test_schema.py`) | Yes |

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

## Frontend tests

| Command (from `frontend/`) | What it checks |
| --- | --- |
| `npm run typecheck` | TypeScript types (`tsc --noEmit`) |
| `npm test` | Component tests with Vitest and Testing Library, `fetch` replaced by fakes |
| `npm run build` | Type check + production bundle |

Component tests cover the three states of the System status card: healthy, database unavailable (HTTP 503) and API unreachable.

## Throwaway test databases

Tests never change the development database `ooad`. They create databases next to it and drop them at the end:

| Database | Used by | What happens there |
| --- | --- | --- |
| `ooad_test_migrations` | `test_migrations.py` | `upgrade head`, `downgrade base`, `upgrade head` again |
| `ooad_test_schema` | `test_schema.py` (fixture `migrated_engine` in `conftest.py`) | Migrated once per test session; each test runs in a transaction that is rolled back |

`test_schema.py` tries to break each business rule directly in PostgreSQL (simulated codes, overlapping missions, fuel hours, budget month, completed orders, e-mail case, audit trail) and expects the database to refuse. It also compares the models with the migrated schema, like `alembic check`.

## Data dictionary check

`tests/unit/test_data_dictionary.py` fails when `docs/data-dictionary.md` no longer matches the models. After changing a model, regenerate it from `backend/`:

```powershell
uv run python -m app.db.data_dictionary
```

## Continuous integration (GitHub Actions)

`.github/workflows/ci.yml` runs on every push to `main` and on every pull request. Four jobs run in parallel:

| Job | What it does |
| --- | --- |
| Backend - lint and tests | Ruff lint and format check; Pytest with coverage against a PostgreSQL 18 service container |
| Frontend - types, tests and build | `npm ci`, TypeScript check, Vitest, Vite production build |
| Docker images build | Builds the backend and frontend images, then runs a smoke test inside each one (backend: Python 3.14 and main imports as the non-root user; frontend: built files present) |
| Secret scan (Gitleaks) | Scans the full Git history for committed secrets |

In CI the variable `REQUIRE_DATABASE=1` is set, so a missing database makes the integration tests **fail** instead of being skipped. This guarantees that a green build really ran them.

Results: the **Actions** tab of the GitHub repository, and the CI badge at the top of the README.

Dependabot (`.github/dependabot.yml`) opens monthly pull requests for Python, npm, GitHub Actions and Docker base image updates. CI must pass before merging them.

## Known warnings

Two deprecation warnings come from dependencies (FastAPI telemetry import, Starlette test client using `httpx`). They do not affect results and will disappear when those libraries update.
