# Roadmap

Estimates assume 10 to 15 hours of work per week. Phases 1 to 4 are the critical path to the MVP. Phases 6 to 8 are optional and can be cut without losing the main demo.

| Phase | Scope | Estimate | Gate to move on |
| --- | --- | --- | --- |
| 1 - Planning | Requirements, architecture, data model, repository layout | 1 week | Owner approves the plan. **Done 2026-12-15.** |
| 2 - Foundation | Docker, PostgreSQL, FastAPI, React, Alembic, CI | 2 weeks | `GET /health` returns 200 with the database connected; React home page opens; first migration applied; CI green. |
| 3 - Data | Synthetic generator with seed, ETL, validation, quality report | 2 weeks | Full simulated dataset loaded; generator and ETL tests pass; quality report generated. |
| 4 - MVP | Executive dashboard, fleet, equipment, maintenance, fuel, costs, auth and RBAC | 4 weeks | Every item in the MVP acceptance checklist below. **Done 2026-12-17.** |
| 5 - BI | Analytical views, star schema, Power BI report, DAX | 2 weeks | 4 facts and 4 dimensions available; Power BI numbers match the API. **Done 2026-12-18** (5 facts, 4 dimensions). |
| 6 - AI (optional) | Statistical anomaly detection, assistant with read-only tools, executive summaries | 3 weeks | Assistant answers the 7 sample questions citing period and source; tests prove it refuses free SQL and writes. **Done 2026-12-23** (ADR-0012; report in docs/assistant-acceptance.md). |
| 7 - Evolution (optional) | Missions UI, HSE, advanced reports, audit and alert screens | 3 weeks | Modules navigable and tested. **In progress** (plan approved 2026-12-23: 8 steps, D21 to D23). |
| 8 - Publication (optional) | E2E tests, security review, docs, demo video, Azure if approved | 2 weeks | Public repository reviewed; demo recorded; Azure only if costs approved. |

Expected MVP: around week 9. Full project: around week 19.

## MVP acceptance checklist

All items met on 2026-12-17; the evidence is in `PROJECT_STATUS.md` (step 4.12).

- [x] `docker compose up` starts `db`, `backend` and `frontend` on a clean Windows 11 machine following only `docs/installation.md`.
- [x] `alembic upgrade head` creates all tables; `alembic downgrade base` reverts without errors.
- [x] The pipeline loads the simulated dataset; running it again does not duplicate rows.
- [x] The quality report lists rejected rows and the reason for each.
- [x] Swagger at `/docs` shows every MVP endpoint with examples.
- [x] The frontend shows data from the API, with no hard-coded data.
- [x] The 8 dashboard cards match the reference SQL query of each KPI.
- [x] Period, vessel, category and status filters change the results.
- [x] The 6 MVP modules are reachable from the sidebar, with loading, empty and error states.
- [x] Login works; a Viewer gets 403 when trying to edit a vessel.
- [x] The sixth login attempt within one minute gets 429.
- [x] CI is green on GitHub Actions: Ruff, Pytest and frontend tests.
- [x] Coverage of at least 80% in `domain/`.
- [x] Secret scan finds nothing; `.env` is not in the repository.
- [x] English and Portuguese READMEs, KPI catalog and data dictionary are up to date.

## Phase 6 plan

Approved on 2026-12-18 (decisions D16 to D20 in ADR-0012).

| Step | Scope |
| --- | --- |
| 6.1 | Statistical anomaly detection, table `equipment_anomalies` (migration 0007), precision and recall report |
| 6.2 | Anomalies in the API and marked on the equipment page |
| 6.3 | Configurable LLM client (OpenAI-compatible, Ollama by default), fake LLM for tests, `check-llm` command. Ollama runs on the host, not in a Compose profile |
| 6.4 | Read-only tools and guardrails, with tests that free SQL, writes, off-topic requests and data the role cannot see are refused |
| 6.5 | `POST /api/v1/assistant/ask` with audit and rate limit |
| 6.6 | Assistant page in the portal, showing the citations |
| 6.7 | Executive summary of the period on the dashboard, numbers checked |
| 6.8 | Acceptance: the 7 sample questions, GIF in the README, docs |

Sample questions for the gate:

1. What was fleet utilization in March 2026?
2. Which vessel burned the most fuel from Dec 2025 to Nov 2026?
3. Which vessels were over budget in Q3 2026?
4. How many maintenance orders are overdue now, and on which equipment?
5. What were fleet MTBF and MTTR in the default period?
6. What anomalies did SIM-PSV-01-ME2 have in the last 30 days?
7. Compare operating cost of SIM-PSV-02 and SIM-PSV-03 in 2026.

## Backlog

- Upgrade to PostgreSQL 19 after it matures.
- Refresh tokens, session rotation, 2FA.
- Real-time streaming of equipment readings.
- Light mode and Portuguese UI (i18n).
