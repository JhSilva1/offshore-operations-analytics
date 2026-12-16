# ADR-0003: uv with pyproject.toml and a lockfile

- **Status:** Accepted
- **Date:** 2026-12-15

## Context

The project needs reproducible Python installs on Windows, in Docker and in GitHub Actions. A plain `requirements.txt` without pinned transitive dependencies can install different versions on different days.

## Decision

Use [uv](https://docs.astral.sh/uv/) to install Python 3.14, create virtual environments and manage dependencies. Each Python package (`backend/`, `pipelines/`) declares its dependencies and tool configuration (Ruff, Pytest) in `pyproject.toml`, and commits `uv.lock`.

## Consequences

- `uv sync` installs exactly the locked versions everywhere.
- One file holds dependencies and tool settings.
- Contributors need uv installed (`winget install astral-sh.uv`).
- If a tool ever requires `requirements.txt`, it can be exported with `uv export`.

## Alternatives considered

- **pip + requirements.txt:** familiar, but no lockfile for transitive dependencies without extra tools.
- **Poetry:** solid, but slower and adds a second tool to manage Python versions.
