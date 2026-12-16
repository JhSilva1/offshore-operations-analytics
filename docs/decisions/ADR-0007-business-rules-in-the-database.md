# ADR-0007: Enforce core business rules in the database

- **Status:** Accepted
- **Date:** 2026-12-16

## Context

Data reaches PostgreSQL through several paths: the API, the ETL pipeline, Power BI (read only) and, during development, manual SQL. A rule checked only in Python is bypassed by any path that does not go through that Python code. The project also needs simulated data to stay coherent (for example, a vessel cannot run two missions at once).

## Decision

Rules that must hold for every row are declared in the schema, versioned by migrations:

| Rule | Mechanism |
| --- | --- |
| Codes of vessels and equipment start with `SIM-` (data is simulated) | `CHECK` |
| Valid statuses, priorities, severities, operating modes | `CHECK ... IN (...)` |
| Dates in order (start before end, completed after started) | `CHECK` |
| Fuel hours between 0 and 24; budgets start on day 1 of the month | `CHECK` |
| No two active missions of the same vessel overlap in time | `EXCLUDE USING gist` with `btree_gist` |
| E-mail unique regardless of letter case | unique index on `lower(email)` |
| Fuel cost always equals consumption × price | generated column |
| Audit trail cannot be changed or deleted | `BEFORE UPDATE/DELETE/TRUNCATE` trigger |

Rules that depend on several tables or on time (for example "a vessel in dry dock has no fuel consumption") stay in the ETL validation and in the application.

## Consequences

- Invalid data is rejected at the source, whatever path it came from.
- Integration tests (`tests/integration/test_schema.py`) try to break each rule directly in PostgreSQL.
- Error messages from the database are technical; the API translates them into clear responses (phase 4).
- Changing a rule needs a migration, which is the intended friction.

## Alternatives considered

- **Validation only in Pydantic/Python:** simpler to read, but bypassed by the ETL, manual SQL and any future service.
- **Triggers for every rule:** more flexible, but harder to read and test than declarative constraints. Used only where no declarative option exists (audit trail).
