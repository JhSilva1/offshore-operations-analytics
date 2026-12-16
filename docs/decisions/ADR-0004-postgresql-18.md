# ADR-0004: PostgreSQL 18 as the database version

- **Status:** Accepted
- **Date:** 2026-12-15

## Context

On 2026-12-15, PostgreSQL 19 had been released less than a month earlier (2026-11-19), while PostgreSQL 18 was at minor release 18.7. Managed cloud offerings and extensions usually take some time to support a new major version.

## Decision

Use PostgreSQL 18 (latest minor) in Docker Compose, CI and, if approved, Azure.

## Consequences

- Mature release with several rounds of bug and security fixes.
- Required extension for the project: `btree_gist`, used by an exclusion constraint that prevents overlapping missions for the same vessel.
- Upgrade to PostgreSQL 19 is tracked in the roadmap backlog.

## Alternatives considered

- **PostgreSQL 19:** newest features, but too recent for a project that values stability.
