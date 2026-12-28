# Architecture

Last reviewed: 2026-12-15 · Status: approved, not yet implemented

OOAD is a **modular monolith**: one backend process, one PostgreSQL database, one deployment. PostgreSQL is the single source of truth for KPI calculations. The data pipeline writes to it; the API and Power BI read from it; the LLM never touches it directly.

## Component diagram

```mermaid
flowchart LR
    subgraph Client["Client"]
        U[User in the browser]
        PBI[Power BI Desktop]
    end

    subgraph FE["Frontend - React + Vite"]
        SPA[SPA: pages, features, components]
        APIC[Typed HTTP client]
    end

    subgraph BE["Backend - FastAPI modular monolith"]
        R[API v1 routers]
        AUTH[JWT auth + RBAC]
        S[Services]
        D[Domain: rules and KPIs]
        REPO[Repositories]
        AI[AI orchestrator + tools]
        LLM[[LLMProvider interface]]
    end

    subgraph DATA["Data"]
        PG[(PostgreSQL 18<br/>schemas public + analytics)]
    end

    subgraph PIPE["Pipelines - Python"]
        GEN[Synthetic generator<br/>configurable seed]
        ETL[ETL: validate, clean, load]
        QR[Quality report]
    end

    subgraph EXT["LLM providers"]
        OLL[Ollama, local]
        CLOUD[Cloud provider<br/>only with approval]
    end

    U --> SPA --> APIC -->|HTTPS + JWT| R
    R --> AUTH
    R --> S --> D
    S --> REPO -->|parameterized SQL| PG
    R --> AI -->|calls tools| S
    AI --> LLM --> OLL
    LLM -.-> CLOUD
    GEN --> ETL -->|idempotent load| PG
    ETL --> QR
    PBI -->|read-only user| PG
```

Dashed line = optional, requires owner approval. Power BI connects with a PostgreSQL user that only has `SELECT` on the `analytics` schema.

## Backend layers

A request always crosses the layers in the same direction. No layer skips another.

1. **API (presentation)** - FastAPI routers. Receives HTTP, validates with Pydantic schemas, calls a service. No business rules, no SQL.
2. **Services (application)** - Orchestrate use cases, e.g. "calculate fleet availability for a period". Own the transaction and call repositories.
3. **Domain** - Pure Python rules with no database: KPI formulas, status enums, business validations. The most tested layer.
4. **Repositories (persistence)** - Parameterized SQLAlchemy queries. The only layer that knows table names.
5. **Models** - ORM mapping. Alembic generates migrations from them.
6. **Core** - Settings from environment variables, security (hashing, JWT), logging, centralized error handling.
7. **Integrations** - External adapters. The first one is the LLM provider, behind an `LLMProvider` interface (phase 6).

## Functional modules

Code is also split by functional area: `auth`, `fleet`, `equipment`, `maintenance`, `fuel`, `costs`, `dashboard`, `alerts`, `audit`. Each module holds its own router, service, repository, schemas and models under `backend/app/modules/<module>/`. A module can later be extracted without rewriting the others. See [ADR-0002](decisions/ADR-0002-package-by-feature.md).

`backend/app/domain/` stays at the top level because KPI rules are shared by several modules.

## Outside the backend

- **Pipelines** - Independent Python package (generator + ETL) that writes to PostgreSQL. Runs on demand, never inside the API process.
- **Analytics** - Each KPI is a reference query in `analytics/sql/kpi/` ([kpi-catalog.md](kpi-catalog.md)), run as is by the API. For BI, a star schema of views in the `analytics` schema (4 dimensions, 5 facts, migration 0006) is read by Power BI through the read-only role `ooad_readonly`; tests prove the views give the same KPI values as the reference queries ([bi.md](bi.md), [ADR-0011](decisions/ADR-0011-star-schema-views-and-power-bi.md)).
- **Anomaly detection** - `python -m ooad_pipelines.anomalies` scores every sensor reading against a robust rolling baseline of its equipment, flags single spikes and slow drifts, and stores them in `equipment_anomalies`. Statistics only, measured against the generator's answer key, which it never reads ([anomaly-detection.md](anomaly-detection.md), [ADR-0012](decisions/ADR-0012-ai-layer-guardrails.md)).
- **Alerts** - `python -m ooad_pipelines.alerts` runs four deterministic rules (SQL in `analytics/sql/alerts/`) after the ETL and raises or resolves rows in `alerts`, one per occurrence, so a second run changes nothing ([alerts.md](alerts.md), decision D22).
- **AI** - The LLM never queries the database. It receives results from predefined tools (Python functions that call services) and only interprets them.

## Abstractions deliberately not used

Generic Unit of Work, CQRS and event buses. They add more cost than value for a single-developer, low-traffic application.

## Decisions

See [docs/decisions/](decisions/).
