# ADR-0001: Modular monolith instead of microservices

- **Status:** Accepted
- **Date:** 2026-12-15

## Context

OOAD is built by one developer, has low traffic and a single business domain (simulated offshore operations). The prompt asks for clear separation of responsibilities and low coupling, and explicitly warns against unnecessary microservices.

## Decision

Build a single FastAPI application split into functional modules with internal layers (router, service, repository, schemas, models). All modules share one PostgreSQL database and one deployment.

## Consequences

- One process to run, debug and deploy; Docker Compose stays small.
- Transactions across modules are plain database transactions, with no distributed consistency problems.
- Module boundaries must be enforced by convention: a module calls another module's service, never its repository.
- If one module ever needs independent scaling, its folder can be extracted into a separate service.

## Alternatives considered

- **Microservices:** rejected. Adds network calls, service discovery, multiple deployments and distributed transactions with no benefit at this scale.
- **Unstructured monolith (everything in a few files):** rejected. Becomes hard to test and to explain as modules grow.
