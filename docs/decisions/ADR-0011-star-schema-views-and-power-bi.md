# ADR-0011: Star schema as views, Power BI Desktop as a project, and a read-only role for BI

- **Status:** Accepted
- **Date:** 2026-12-17

## Context

Phase 5 adds a BI layer. Its gate: a star schema with at least 4 facts and 4 dimensions, and a
Power BI report whose numbers match the API. The data is small (about 91,000 rows), all
simulated, and refreshed by an ETL run on demand. Paid services need the owner's approval, and
the AI layer of phase 6 will need read access to the same data.

## Decision

Approved by the owner on 2026-12-17 (decisions D12 to D15):

- **D12 - Star schema as plain views** in the `analytics` schema (migration 0006): 4 dimensions
  (`dim_date`, `dim_vessel`, `dim_equipment`, `dim_cost_category`) and 5 facts
  (`fact_vessel_day`, `fact_fuel`, `fact_cost`, `fact_maintenance_order`, `fact_equipment_run`).
  Not materialized, so they are always current and the ETL does not change. Each fact has the
  grain that lets its KPI add up by day; every date is in UTC whatever the session time zone.
- **D13 - Power BI Desktop in Import mode, saved as a Power BI Project (PBIP).** The model and
  the report are plain-text files under `analytics/powerbi/`, versioned in Git; the imported
  data stays in an ignored cache file. Nothing is published to the Power BI Service, which needs
  a paid licence.
- **D14 - A read-only database role, `ooad_readonly`,** that can read the `analytics` views and
  nothing else. It has no password in the repository: `python -m app.cli
  set-readonly-db-password` turns on LOGIN with `POSTGRES_READONLY_PASSWORD` from `.env`, like
  `ooad_api` (ADR-0010).
- **D15 - The API keeps running the KPI reference queries** in `analytics/sql/kpi/`. Tests prove
  that the star views give the same values for the full year, one month and one vessel; moving
  the API onto the views can come later.

## Consequences

- Power BI sees only the star views: no users, password hashes, audit logs or raw tables.
- A KPI is defined twice (the reference query and a DAX measure over the views). The
  reconciliation tests (step 5.2) and the Power BI check against the API (step 5.5) keep them equal.
- The views assume what the ETL guarantees: hour meters never go back (MTBF), missions of one
  vessel do not overlap (utilization), and periods start and end on whole UTC days.
- `dim_date` covers whole calendar years around the data, so a report without a period filter
  includes future days with no activity; the report always sets a period.
- Power BI Desktop runs only on Windows; the report is built and checked on the owner's machine,
  not in CI.

## Alternatives considered

- **Materialized views or star tables filled by the ETL:** faster on large data, but they go
  stale and add a refresh step; not needed at this size.
- **Move the API onto the views now:** one formula less, but it rewrites working, tested
  endpoints in the same phase; kept for later.
- **`.pbix` file in Git:** a binary that cannot be reviewed or merged, and it carries the data.
- **Publish to the Power BI Service:** needs a Pro or Fabric licence (paid).
- **Reuse `ooad_api` for Power BI:** it can write and read every table; BI needs neither.
