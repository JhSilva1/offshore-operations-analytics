# ADR-0002: Organize the backend by functional module

- **Status:** Accepted
- **Date:** 2026-12-15

## Context

The original repository proposal grouped backend code by technical layer: `api/`, `services/`, `repositories/`, `schemas/`, `models/`. With 9 modules, a single change to the fleet feature would touch five distant folders.

## Decision

Group code by functional module under `backend/app/modules/<module>/`, each with `router.py`, `service.py`, `repository.py`, `schemas.py` and `models.py`. Shared concerns stay at the top level: `core/` (settings, security, logging, errors), `db/` (engine and session), `domain/` (KPI formulas and business rules used by several modules) and `integrations/` (external adapters).

## Consequences

- Everything about one feature lives in one folder, which helps navigation, review and testing.
- The layered rule still applies inside each module: router calls service, service calls repository.
- Cross-module access goes through the other module's service, never its repository.
- Clarification (2026-12-16, step 4.4): a repository may read other modules' tables in a read-only join (for example the vessel detail counts equipment and open orders). Writes to another module's tables always go through that module's service.
- Alembic must import every module's `models.py`; this is handled in `backend/app/db/base.py`.

## Alternatives considered

- **Package by layer** (the original proposal): simpler to start, but scatters each feature and makes module boundaries invisible.
