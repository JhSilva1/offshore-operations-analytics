# Project context

Last reviewed: 2026-12-15

## Goal

Build a professional-grade, solo portfolio application that demonstrates data engineering, backend, frontend, BI and applied AI skills on an offshore operations theme, aimed at technology roles in oil, gas and offshore companies.

All data is simulated. The project has no link to any real company.

## Approved scope

The planning document (phase 1) was approved on 2026-12-15 with decisions D1 to D7:

| # | Decision | Choice |
| --- | --- | --- |
| D1 | MVP scope | 6 modules: executive dashboard, fleet, equipment, maintenance, fuel and energy, operating costs. Missions exist as data only until phase 7. |
| D2 | Backend organization | By functional module: `backend/app/modules/<feature>/` |
| D3 | Python tooling | uv + `pyproject.toml` + lockfile |
| D4 | Database | PostgreSQL 18 |
| D5 | Extra tables | `cost_budgets` and `etl_runs` |
| D6 | Currency and units | USD; fuel in m³; temperature in °C; pressure in bar; vibration in mm/s |
| D7 | License | MIT |

## Architecture

Modular monolith with layered modules:

- **API** (FastAPI routers): HTTP, input validation, no business rules.
- **Services**: use cases and transactions.
- **Domain**: pure Python business rules and KPI formulas. Most tested layer.
- **Repositories**: parameterized SQLAlchemy queries. Only layer that knows tables.
- **Models**: ORM mapping; Alembic migrations are generated from them.
- **Core**: settings from environment variables, security, logging, error handling.
- **Integrations**: external adapters, starting with the `LLMProvider` interface in phase 6.

Outside the backend: `pipelines/` (generator + ETL, run on demand), `analytics/` (SQL views read by the API and Power BI).

Details: `docs/architecture.md`.

## Stack (target versions checked on 2026-12-15)

| Area | Choice |
| --- | --- |
| Backend | Python 3.14, FastAPI 0.14x (minor pinned), Pydantic 2, SQLAlchemy 2.1, Alembic, psycopg 3 |
| Security | PyJWT, pwdlib with Argon2, slowapi for rate limiting |
| Database | PostgreSQL 18 |
| Frontend | Node.js 26 LTS, React 19.3, TypeScript 7, Vite 8, Tailwind CSS 4, Recharts, Lucide, React Router, TanStack Query; nginx (unprivileged) serves the build in Docker |
| Data | Pandas, NumPy, Faker |
| Tests | Pytest, pytest-cov, Ruff, Vitest, Testing Library |
| Infra | Docker Desktop + Docker Compose, GitHub Actions |
| BI | Power BI Desktop |
| AI (phase 6) | Ollama locally; paid providers only with owner approval |
| Cloud (phase 8) | Azure, optional, only after cost approval |

## Data model (phase 3)

20 tables: `roles`, `permissions`, `role_permissions`, `users`, `vessel_types`, `vessels`, `equipment_types`, `equipment`, `equipment_readings`, `maintenance_types`, `maintenance_orders`, `fuel_records`, `cost_categories`, `operational_costs`, `cost_budgets`, `mission_types`, `missions`, `alerts`, `audit_logs`, `etl_runs`.

Deferred to phases 6 and 7: `operational_events`, `safety_incidents`, `weather_records`, `ai_insights`.

Implemented in migrations `0002` (schema) and `0003` (reference data). Full description: `docs/data-dictionary.md` (generated from the models).

Vessel types: PSV, AHTS, RSV, OSRV, CREW. Business rules in the schema: ADR-0007.

Conventions: `BIGINT GENERATED ALWAYS AS IDENTITY` keys, unique business `code` columns, `TIMESTAMPTZ` in UTC, `NUMERIC(14,2)` money, units in column names, `VARCHAR` + `CHECK` for statuses.

## User roles

Administrator, Operations Manager, Maintenance Analyst, Data Analyst, Viewer.
