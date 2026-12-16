# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- FastAPI backend skeleton (`backend/`): typed settings from environment variables, SQLAlchemy engine and session, `GET /api/v1/health` returning 200 or 503 depending on the database.
- Backend `pyproject.toml` and `uv.lock` (FastAPI 0.149, SQLAlchemy 2.1, psycopg 3, Pydantic Settings), Ruff and Pytest configuration.
- API tests with a faked database and integration tests against the real PostgreSQL.
- Backend `Dockerfile` (non-root user, image health check) and `backend` service in Docker Compose, started only after the database is healthy.
- `docker-compose.yml` with PostgreSQL 18, a named volume, a health check and a port bound to `127.0.0.1`.
- `POSTGRES_HOST_PORT` in `.env.example`.
- `docs/installation.md` for Windows, including virtualization troubleshooting.
- Repository skeleton following the approved layout.
- Project context files: `CLAUDE.md`, `PROJECT_CONTEXT.md`, `PROJECT_STATUS.md`, `ROADMAP.md`.
- English and Portuguese READMEs with the simulated-data disclaimer.
- Architecture document and ADRs 0001 to 0005.
- `.gitignore`, `.gitattributes` (LF line endings), `.editorconfig` and `.env.example`.
- MIT license.
