# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Phase 7 done (2026-12-28)

- ADR-0013: read-only missions (D21), alerts raised by fixed rules after the ETL (D22), CSV exports and a Power BI page as advanced reports (D23), simulated HSE and the permission `hse:read`.
- README (English and Portuguese): missions, alerts, HSE, audit log and the wider CSV exports in "What it does"; screenshots of the mission timeline, alerts, HSE and the Power BI page "Missions & HSE"; limitations updated; phase 7 marked done.
- ROADMAP and PROJECT_STATUS: phase 7 done; phase 8 waits for the owner's decision.

### Added (phase 7, step 7.8b)

- Power BI: tables `fact_mission`, `fact_hse_event` and `fact_hse_hours` with 6 relationships and 13 measures (missions completed, on time %, average delay, cost variance; hours worked, HSE events, recordable and lost-time injuries, near misses, days lost, and the three rates per 200,000 hours), and a fifth page "Missions & HSE". `docs/bi.md` has the DAX check query and the expected values.

### Added (phase 7, step 7.8a)

- Migration `0011`: views `analytics.fact_mission`, `analytics.fact_hse_event` and `analytics.fact_hse_hours` for Power BI (read by `ooad_readonly`). Added up, they give the same mission performance and HSE rates as the reference queries, in UTC and other time zones (`test_star_schema.py`).
- `GET /api/v1/alerts/export.csv` (with `reports:export`, audited) and the Export CSV button on the alerts page.

### Added (phase 7, step 7.7)

- HSE KPIs (`docs/kpi-catalog.md#hse-rates`): reference queries `hse_rates.sql`, `hse_monthly.sql` and `hse_by_vessel.sql` (recordable injury, lost-time injury and near-miss rates per 200,000 hours worked), checked against pandas in `test_kpi_reference.py`.
- Migration `0010`: permission `hse:read`, for every role.
- HSE API, read only: `GET /api/v1/hse/summary` (rates, month by month, per vessel, days since the last lost-time injury, open investigations), `GET /api/v1/hse/events` (filters by type, severity, investigation, vessel, days and text) and `GET /api/v1/hse/events/export.csv` with `reports:export` (audited).
- "HSE" page in the portal: Rates (indicator cards, near misses and injuries per month with the table, vessels by recordable injury rate) and Events (filters, links to missions and equipment, CSV). Simulated data, labelled as no benchmark.

### Added (phase 7, step 7.6)

- Simulated HSE data (`docs/simulation-assumptions.md`): the generator writes `hse_worked_hours.csv` (288 rows on seed 42: hours worked per vessel and month, from the people on board each day) and `hse_events.csv` (1,065 events: observations, near misses, injuries by care needed, property damage, environmental), from its own random stream; every other generated file is byte-identical to before. A planted hotspot vessel reports 2.5 times more events. All rates are assumptions of the simulation, not industry statistics.
- Migration `0009`: tables `hse_events` and `hse_worked_hours`, with checks (types, severity, lost days only for lost-time injuries, closed events have a closing time, months start on day 1). Schema and migration tests now expect 23 tables.
- ETL: both files are validated and loaded idempotently (natural keys: event code; vessel and month).
- Tests: `pipelines/tests/test_hse_generation.py` (hours follow the daily plan, nobody works on a laid-up vessel, events agree with missions and equipment, database rules, rates near the assumptions, hotspot); ETL counts updated.

### Added (phase 7, step 7.5)

- Audit trail API, read only, permission `audit:read` (Administrator): `GET /api/v1/audit` (filters by user, action, entity type and id, days in UTC with the end day included; latest first), `GET /api/v1/audit/facets`, `GET /api/v1/audit/export.csv` with `reports:export` (the download is audited). Vessels, maintenance orders and users show their code or email; alerts show their number.
- "Audit log" page in the portal: who, what, when, from which IP, links to vessels and orders, and the recorded changes on demand.

### Added (phase 7, step 7.4)

- Alerts API (`docs/alerts.md`): `GET /api/v1/alerts` (state, severity, rule, vessel, text; most severe first), `GET /api/v1/alerts/summary`, `GET /api/v1/alerts/{id}`, and with `alerts:write` `POST /api/v1/alerts/{id}/acknowledge` and `POST /api/v1/alerts/{id}/resolve` (optional note). Both are audited and answer 409 when repeated. No endpoint creates or deletes alerts.
- Budget alerts hide their amounts from roles without `costs:read`.
- Alerts page in the portal (menu item "Alerts" with the number waiting): filters, links to the vessel, equipment and order, who acknowledged or resolved and when, and the Acknowledge and Resolve buttons for roles with `alerts:write`.

### Added (phase 7, step 7.3)

- Alert rules (decision D22, `docs/alerts.md`): `python -m ooad_pipelines.alerts` (with `--dry-run` and `--as-of`) raises and resolves alerts from four deterministic rules in `analytics/sql/alerts/`: sensor anomaly episodes, budget overruns of the last 3 closed months, overdue maintenance orders and failed equipment. One alert per occurrence; a second run raises nothing; alerts handled by a user are never changed; nothing is deleted.
- Migration `0008`: `alerts.dedup_key` (unique per rule), `alerts.resolved_by_user_id`, a check on the rule codes, and `UPDATE` on `alerts` for the API role (acknowledge and resolve, step 7.4).
- `pipelines/tests/integration/test_alerts.py`: what each rule raises, the overdue alerts equal the overdue KPI, budget thresholds, anomaly episodes end only with evidence, idempotence, dry run, resolving and raising again with a new key, user-handled alerts left alone, and the API role cannot insert or delete.

### Added (phase 7, step 7.2)

- Missions in the portal (menu item "Missions", permission `missions:read`), read only:
  - List with filters (text, vessel, type, status, planned start), sorting, pages, how late each mission ended, and CSV export for roles with `reports:export`.
  - Detail: route, vessel, planned and actual dates, delay, fuel of the mission and, with `costs:read`, its direct cost against the estimate.
  - Timeline: a Gantt chart of six weeks, one lane per vessel, moved two weeks at a time, filtered by vessel and type. Completed, in-progress and planned missions differ by fill and outline, not only color; the time past the planned end is striped; every bar is a link with a full text label, and the same missions are available as a table.
  - Performance: completed missions, on time %, average delay and cost variance for the chosen months and vessel, plus the table by mission type.

### Changed (phase 7, step 7.2)

- `GET /api/v1/missions/timeline`: a mission still open after its planned end now ends at the planned end (flagged `late`) instead of being stretched to today. Stretched bars overlapped the next mission of the same vessel, because the simulated export (as of 2026-12-01) is older than today.

### Added (phase 7, step 7.1)

- Missions API, read only (decision D21), permission `missions:read`:
  - `GET /api/v1/missions`: list with filters (vessel, mission type, status, planned start, text), sorting and pages; each mission says whether it is late and by how many hours.
  - `GET /api/v1/missions/{code}`: detail with the fuel of its linked fuel records.
  - `GET /api/v1/missions/performance`: on time %, average delay and cost variance of the completed missions, for the fleet and per mission type, plus the missions per status.
  - `GET /api/v1/missions/timeline`: one lane per active vessel with its missions in a window of up to 92 days, for a Gantt chart.
  - `GET /api/v1/missions/export.csv`: the filtered list, with `reports:export`; the download is audited.
  - Costs are `null` for roles without `costs:read` (Viewer).
- Reference queries `analytics/sql/kpi/mission_performance.sql` and `missions_by_type.sql`, in the KPI catalog, checked against pandas in `test_kpi_reference.py`.
- `app/domain/missions.py`: delay, lateness and cost variance rules, with unit tests.

### Phase 6 done (2026-12-23)

- `docs/assistant-acceptance.md`: the seven sample questions answered by `qwen3:4b-instruct` on a CPU, 7 of 7 with every item of their reference.
- README (English and Portuguese): assistant and anomaly detection in "What it does", an Assistant section with a short GIF (`docs/images/assistant-demo.gif`, the model's wait shortened), the limitation of answer time on a CPU; phase 6 marked done.
- ROADMAP and PROJECT_STATUS: phase 6 done; phases 7 and 8 wait for the owner's decision.

### Added (phase 6, step 6.8)

- `python -m app.cli sample-questions --email ... [--output file]`: asks the seven sample questions of the phase 6 gate and writes a Markdown report (answers, sources, tools, times, pass or not). Each question has a reference from the same tools run with the right period; an answer missing any of it is marked incomplete.

### Changed (phase 6, step 6.8)

- `cost_vs_budget` also returns `over_budget_count` and `over_budget_vessels`; `equipment_anomalies` returns `readings_in_window` and `latest_reading_at`, and says so when its window has no readings.
- The assistant's prompt: dates left out for "now", "recent" or "last N days"; every listed item named with the count; "in 2026" ends on 2027-01-01.

### Added (phase 6, step 6.7)

- `POST /api/v1/assistant/summary` (permission `dashboard:read`): an executive summary of the dashboard KPIs for a period, fleet or one vessel. Fixed sentences are always built from the `get_kpis` values; a configured model may reword them, and its text is kept only when every number matches. Falls back to the sentences when the model is off, fails or adds a number (`source`, `reason`). Cost figures stay hidden from roles without `costs:read`. Logged as `AI_QUERY`.
- nginx waits up to 600 s for `/api/v1/assistant/` (the default 60 s answered 504 while a local model was still working); a 504 now reads "No answer in time".
- Dashboard: a **Write a summary** panel under the KPI cards, for the period and vessel shown, saying whether the text was worded by the model (figures checked) or built from fixed sentences.

### Added (phase 6, step 6.6)

- Portal page **Assistant** (`/assistant`, in the menu for every signed-in user): a question box (Enter to ask, 500 characters), the seven sample questions as one-click buttons, the seconds elapsed while the model works, and each answer with its sources (period shown with its last day), the tools called with any refusal, notes for refusals and template answers, the model and the time taken. Says when the assistant is off or the model cannot be reached. Answers stay on the page only.
- `frontend/tests/assistant.test.tsx` (4 tests).

### Added (phase 6, step 6.5)

- `POST /api/v1/assistant/ask` (any signed-in user): refuses write and SQL requests before the model; runs the model's tool calls in read-only savepoints (at most 3 rounds of 3 calls, then no tools); checks every number of the answer against the tool results and replaces a failing answer with a template built from those results; returns the citations from the tools, the tools called with any refusal, the model and the time taken. 503 when the assistant is off or the model cannot be reached, 502 when the model answers something unusable.
- `GET /api/v1/assistant/status`: on or off, the model, and the tools of your role.
- One `AI_QUERY` audit row per question (user, question, tools, outcome; never the answer).
- `ASSISTANT_RATE_LIMIT` (default 10 questions a minute per client IP), in `.env.example` and Compose.
- `python -m app.cli ask --email ... "question"`: the same path from the command line, with sources.
- For `qwen3` models the system prompt turns off the thinking phase; `<think>` blocks are removed from answers.
- Shorter prompt and tool results for small local models on a CPU (compact JSON; codes instead of names; about 6,000 characters for a two-call question). A model timeout names the call that failed.
- Default local model `qwen3:4b-instruct` (Qwen3-4B-Instruct-2507: no thinking phase) instead of `qwen3:4b`, which on a CPU spent its whole reply thinking; default `LLM_TIMEOUT_SECONDS` 300. The prompt spells out that a period "Dec 2025 to Nov 2026" ends on 2026-12-01.
- `LLM_MAX_TOKENS` (default 600) caps each reply, so a small model cannot repeat itself until the timeout; for `qwen3` the no-thinking switch also goes in the question turn.

### Added (phase 6, step 6.4)

- Assistant tools (`backend/app/modules/assistant/tools.py`), a closed list of six read-only queries: `get_kpis`, `fuel_by_vessel`, `cost_vs_budget`, `overdue_orders`, `equipment_anomalies`, `list_vessels`. They reuse the dashboard's reference queries and the API services, so their numbers equal the pages'. Each needs the permission of the matching page, validates its arguments (codes and dates only, no unknown fields) and returns a citation (tool, source, period or date, subject).
- Tools run in a `READ ONLY` database transaction: a tool that tries to write is stopped by PostgreSQL.
- Guardrails (`guardrails.py`): requests to change data and SQL are refused before any model call; numbers in an answer that no tool result supports are reported.
- Tests: `tests/unit/test_assistant_guardrails.py` and `tests/integration/test_assistant_tools.py` (tool values equal the dashboard API, Viewer refused costs, unknown tools and injected arguments refused, a writing tool stopped).

### Changed (phase 6, step 6.4)

- Sample question 6 now asks about SIM-PSV-01-ME2, which has flags in the last 30 days of the seed-42 data.

### Added (phase 6, step 6.3)

- LLM client for any OpenAI-compatible chat endpoint (`backend/app/integrations/llm.py`): temperature 0, tool calls read from text or object arguments, clear errors for unreachable or slow endpoints and unreadable answers, the key only in the request header. `FakeLlm` plays scripted replies in tests; no test calls a real model.
- Settings `LLM_BASE_URL` (empty = assistant off), `LLM_MODEL` (default `qwen3:4b`), `LLM_API_KEY`, `LLM_TIMEOUT_SECONDS`, in `.env.example` and passed to the backend container, which can reach a model on the host at `host.docker.internal`.
- `python -m app.cli check-llm`: a plain request and a tool-call request to the configured model, with timings.
- `docs/assistant.md`: model choice (local Ollama by default, hosted free tiers as alternatives) and the check.

### Changed (phase 6, step 6.3)

- `httpx` moved from the test dependencies to the backend's runtime dependencies (the LLM client uses it).
- The sign-in test waits up to 12 s for the page loaded on demand; it timed out once under a full run on Windows.

### Added (phase 6, step 6.2)

- `GET /api/v1/equipment/{code}/anomalies` (permission `equipment:read`): readings flagged by the anomaly detection, oldest first, with kind (spike or drift), the sensor that moved most, its value, its usual value and the score. Same window rules as the readings (default: the 30 days up to the latest reading; at most 366 days; up to 5,000 flags with a `truncated` flag). The generator's answer key is not exposed.
- `anomalies_last_30_days` in `GET /api/v1/equipment/{code}`.
- Equipment page: a red ring on each flagged reading of the sensor's chart, with the kind and the usual value in the tooltip; an "Anomaly flag" column in the reading table; the count of flagged readings of the last 30 days under Health. If the flags fail to load, the readings still show, with a note.

### Added (phase 6, step 6.1)

- Statistical anomaly detection on the sensor readings (`pipelines/ooad_pipelines/anomaly/`): a robust rolling baseline per equipment and sensor finds single spikes, and a smoothed health index of temperature, pressure and vibration finds slow drifts before failures. No machine learning, no LLM.
- `python -m ooad_pipelines.anomalies` stores the flags in the new table `equipment_anomalies` (migration `0007`), replacing them on each run, and writes `data/processed/anomaly_report.md` measured against the generator's answer key. Seed 42: 72 of 73 drift episodes found with a median of 4.8 days of warning, precision 0.88.
- ADR-0012 (decisions D16 to D20 for phase 6), `docs/anomaly-detection.md`, the phase 6 plan and sample questions in `ROADMAP.md`.

### Changed (phase 6, step 6.1)

- Installation guide: run the anomaly command after the ETL.
- Data dictionary regenerated with `equipment_anomalies`; schema tests expect 21 tables.

### Changed (phase 5 closing)

- Phase 5 (BI) marked done in `ROADMAP.md` and `PROJECT_STATUS.md`.
- Both READMEs: a Power BI section with the 4 report pages, phase 5 done, BI in the stack.
- Power BI screenshots renamed to `docs/images/powerbi-*.jpg` (they are JPEG files).

### Added (phase 5, step 5.4)

- Power BI report pages: Executive (laid out on a 1920 x 1080 grid, monthly sort), Fuel & CO2, Maintenance & reliability and Cost vs budget, each with period and vessel slicers, cards, two charts and a table by vessel.
- Power BI measures: operating hours at sea, fuel per hour at sea and fuel cost (as in `fuel_consumption.sql`, port hours excluded).

### Added (phase 5, step 5.3)

- Power BI model (`analytics/powerbi/OOAD.SemanticModel`): `dim_date` marked as the date table, 15 relationships from the facts to the dimensions (due and completion dates of maintenance orders as inactive roles), and 12 DAX measures in folders: the 8 dashboard KPIs, actual cost of vessels, budget, failures and run hours.
- `docs/bi.md`: how to open and refresh the project, the model, the measures, and a DAX query to check them against the API with expected values for three scenarios.

### Changed (phase 5, step 5.3)

- Power BI automatic date tables and relationship auto-detection turned off; the auto-detected relationships, including one from equipment to vessels that made the vessel filters ambiguous, replaced by the 15 above.
- `.gitignore`: the imported data (`.pbi/cache.abf`) and local settings of the Power BI project stay out of Git.

### Added (phase 5, step 5.1)

- Migration `0006`: a star schema of views in the `analytics` schema for BI, with 4 dimensions (`dim_date`, `dim_vessel`, `dim_equipment`, `dim_cost_category`) and 5 facts (`fact_vessel_day`, `fact_fuel`, `fact_cost`, `fact_maintenance_order`, `fact_equipment_run`). Dates are UTC whatever the session time zone.
- Read-only database role `ooad_readonly` for Power BI: it reads the star views and nothing else. `python -m app.cli set-readonly-db-password` turns on its sign-in with `POSTGRES_READONLY_PASSWORD`; the `migrate` task now receives that variable.
- Tests: the role's rights and the list of views (backend); every row reaching the views and the 8 dashboard KPIs from the views equal to the reference queries for 4 periods and vessels, as `ooad_readonly` and in two non-UTC time zones (pipelines, 73 tests).
- `docs/bi.md` (model, KPIs over the views, role setup) and ADR-0011 (decisions D12 to D15).

### Fixed (phase 4 closing)

- `docs/installation.md` step 4 now starts only the database (`docker compose up -d db`). A plain `docker compose up -d` there started the backend before its database role had a password, so it stayed unhealthy; found in the clean-install acceptance run.

### Changed (phase 4 closing)

- Phase 4 (MVP) marked done: every item of the acceptance checklist in `ROADMAP.md` ticked, with the evidence in `PROJECT_STATUS.md`; both READMEs show phase 4 done and phase 5 next.

### Added (phase 4, step 4.12)

- Swagger request examples for `VesselUpdate` and `OrderUpdate`, the two update bodies that had none.
- CI step "Domain rules coverage, unit tests only (at least 80%)": the unit tests alone must cover at least 80% of `app/domain` (MVP criterion).
- Screenshots of the portal with seed-42 data in `docs/images/` (dashboard, equipment readings, maintenance orders, costs).

### Changed (phase 4, step 4.12)

- `README.md` and `README.pt-BR.md` rewritten for the MVP: status table, what each module does, screenshots, KPI reference SQL in the architecture paragraph, getting started with the demo accounts, known limitations.
- `docs/installation.md` reordered for a first install: get the code, environment, database, migrations, API role, simulated data, demo accounts, then the portal and a per-role tour; tests and hot reload come after.
- `docs/testing.md` documents the domain coverage gate.

### Fixed

- Frontend test "creates a vessel and opens it" now answers the detail request that follows the creation. Without it the test raced a 404 and failed now and then on fast machines (CI run #30).

### Added (phase 4, step 4.11b)

- Fuel page (`/fuel`, `fuel:read`): fuel burned, hours at sea, fuel per hour at sea and estimated CO2 (with the factors written out: 0.85 t/m³ assumed density, 3.206 EU MRV default factor); the split by operating mode; fuel per day for periods up to 366 days, per month for longer ones; the fuel records with an operating-mode filter, sort, pages and CSV, with price and cost only for roles with `costs:read`.
- Costs page (`/costs`, `costs:read`, not Viewer): total operating cost, cost tied to vessels, budget and budget variance; cost against budget per month; splits by category, cost center and vessel (with a Head office row); the cost ledger with category, cost center, vessel-or-head-office and source filters, links to the maintenance order behind a cost, sort, pages and CSV.
- Shared pieces: `usePeriodParams` and `PeriodFilters` (month range and vessel in the address, now also used by the dashboard and reliability pages), `StatCard`, and `ShareTable` (a breakdown with its share as a bar and a number).
- 8 frontend tests (fuel page, costs page, period length). The fuel and cost pages are loaded on demand.

### Removed

- The "built in a later step" placeholder page: every page of the MVP now shows API data.

### Added (phase 4, step 4.11a)

- Maintenance pages: `/maintenance` (orders with search, vessel, type, status, priority, opened-date and "Only overdue" filters, a removable equipment filter from the equipment page, "N days late", server-side sort, pages, CSV export, "New order" with `maintenance:write`), `/maintenance/orders/:code` (order, equipment, vessel, dates, downtime, costs or a `costs:read` note, description), `/maintenance/new` and `/maintenance/orders/:code/edit`, and `/maintenance/reliability` (fleet MTBF and MTTR and the items with most failures, by month range and vessel).
- Order workflow on the order page: only the moves the API allows (Schedule, Back to open, Start work, Complete, Cancel order). Complete asks for downtime and, with `costs:read`, labor and parts cost; Cancel asks to confirm because a cancelled order cannot be reopened.
- Order form: a corrective order needs a failure mode and other types have none; the due date cannot be in the past; an edit sends only what changed and never the equipment or type.
- 14 frontend tests (orders list, workflow, form, reliability, form rules). `mockApi` route functions now receive the request body.

### Added (phase 4, step 4.10b)

- Equipment pages: `/equipment` (search, vessel, type, status and criticality filters, server-side sort, pages of 25, "Past due" next to an overdue maintenance date, CSV export for roles with `reports:export`) and `/equipment/:code` (health in words, the latest reading against the simulated ranges, particulars and maintenance, sensor readings for 7, 30 or 90 days or 1 year counted back from the latest reading).
- Readings charts: one small chart per measure (temperature, pressure, vibration), each on its own scale, with the simulated normal range as a shaded band and amber dots on readings outside it; every reading also as a table with the range check in words. The equipment detail page is loaded on demand.
- `SearchField` (debounced search shared by the fleet and equipment lists; it follows the address after Back or "Clear filters") and `lib/dates.ts` (dates shown in UTC).
- 8 frontend tests (equipment list, detail, reading window, empty and not-found states, range checks).

### Added (phase 4, step 4.10a)

- Fleet pages: `/fleet` (list with search, type and status filters, server-side sort, pages of 25, CSV export for roles with `reports:export`), `/fleet/:code` (current mission, equipment count, open orders, particulars), `/fleet/new` and `/fleet/:code/edit` (only with `vessels:write`; the form checks the same limits as the API, an edit sends only the changed fields, and the API's field errors appear next to the fields).
- Shared list and form pieces: `useListParams` (filters, sort and page in the address), `Pagination`, `SortHeader`, `StatusBadge`, `Field`, and class lists in `components/ui/styles.ts`.
- `ApiError.fields`: the field messages of a 422; "Already used" for a 409.
- 18 frontend tests (fleet list, detail, form, form rules).

### Changed

- The dashboard charts start at a fixed size before the browser measures them. In tests (`frontend/tests/setup.ts`) the charts get a fixed size, `findBy` and `waitFor` wait up to 5 s, and the lazily loaded dashboard is imported before its tests, so slower machines neither fail by timeout nor print Recharts or `act(...)` warnings.
- The monthly table on the dashboard leaves out the cost columns for roles without `costs:read`.

### Added (phase 4, step 4.9)

- Executive dashboard page (`/`): the 8 KPI cards with one line of context each from the reference query (for example "248 of 290 orders done on time"), the overdue-orders line, monthly charts (fleet utilization, fuel with estimated CO2 on hover, cost against budget), the monthly values as a table, and a sortable table of every vessel.
- Filters in whole months and by vessel, kept in the address (`?from=2025-12&to=2026-11&vessel=SIM-PSV-03`) so a view can be bookmarked; the default is the last 12 complete months, like the API.
- Numbers are shown exactly as the API sends them (decimal strings with thousands separators); the page never recomputes a KPI. Cost cards, the cost chart and cost columns say they need `costs:read` for the Viewer role.
- Chart colors `--color-series-1` and `--color-series-2` in `frontend/src/index.css`, checked as a pair on the dark surface for color-vision deficiency and contrast.
- 18 frontend tests (dashboard page with fake API answers, number formats, period rules).

### Changed

- `frontend/package.json`: dependency `recharts` 3. The dashboard page is loaded on demand, so the chart library is not in the first download.
- Frontend files formatted with Prettier (print width 100).

### Changed (documentation)

- The working rules, constraints and commands for contributors are now `docs/development-guide.md`.

### Added (phase 4, step 4.8)

- Frontend shell with React Router: sign-in page (cookie session, demo account list, messages for a wrong password with the lockout rule, too many attempts and API down), protected routes that return to the page asked for, sidebar and small-screen menu showing only the modules the role may open, user name and role with Sign out, "No access" and "Page not found" pages, skip link.
- Shared states in `frontend/src/components/ui/states.tsx` (loading, empty, error with retry, no access) and `PageHeader`.
- `apiRequest()` in `frontend/src/lib/api.ts`: same-origin calls with the session cookie, the API's `detail` as the error message, status 0 for a network failure. Any 401 signs the user out locally (`frontend/src/lib/queryClient.ts`); 4xx answers are never retried.
- Module pages (dashboard, fleet, equipment, maintenance, fuel, costs) say which later step builds them and which API they will use; no made-up numbers.
- 22 frontend tests (sign-in, layout per role, HTTP client, error messages).

### Changed

- The System status card moved to its own page, `/system`.
- `frontend/package.json`: dependency `react-router` 8; Node 22.22 or newer (needed by React Router 8; Docker and CI use Node 26).

### Added (phase 4, step 4.7)

- Fuel API (permission `fuel:read`, read-only): `GET /api/v1/fuel/summary` (fuel, hours at sea, fuel per hour, estimated CO2, fuel per operating mode), `GET /api/v1/fuel/daily` (at most 366 days), `GET /api/v1/fuel/monthly`, `GET /api/v1/fuel/records` (pages, filters by vessel, mode and dates, sort) and `GET /api/v1/fuel/records/export.csv` (also `reports:export`, audited). Fuel prices and costs are `null` for roles without `costs:read`.
- Costs API (permission `costs:read`, so not for Viewer; read-only): `GET /api/v1/costs/summary` (total split by category, vessel and cost center), `GET /api/v1/costs/monthly` (cost against budget per month and for the whole period), `GET /api/v1/costs/lines` (ledger, filters by vessel, head office, category, cost center, source and dates) and `GET /api/v1/costs/lines/export.csv` (also `reports:export`, audited).
- Reference queries `fuel_by_day.sql`, `fuel_by_mode.sql`, `cost_by_category.sql`, `cost_by_vessel.sql` and `cost_by_cost_center.sql`, with a catalog section; pipelines tests check that their rows add up to the KPIs and match a pandas calculation.
- `app/core/period.py`: the `start`, `end` and `vessel_code` parameters shared by report endpoints; `app/domain/fuel.py`: the 366-day limit of daily series.
- 35 tests in the backend (3 fuel rules, 10 fuel API, 7 costs API, and 15 checks that the `ooad_api` role can run every reference query) and 9 in the pipelines.

### Changed

- `docs/installation.md` and the development guide: migrations run with `docker compose run --rm --build migrate`, because `docker compose up -d --build` does not rebuild the one-off `migrate` image.
- The dashboard schemas take `NOTICE` and `Period` from `app/core/period.py`.

### Added (phase 4, step 4.6)

- Maintenance API: `GET /api/v1/maintenance/orders` (newest first; filters by vessel, equipment, type, status, priority, overdue and opening dates; search), `GET /api/v1/maintenance/orders/{code}`, `POST /api/v1/maintenance/orders` and `PATCH /api/v1/maintenance/orders/{code}` (permission `maintenance:write`: Administrator and Maintenance Analyst), `GET /api/v1/maintenance/orders/export.csv`, `GET /api/v1/maintenance/reliability`.
- Order workflow in `app/domain/maintenance.py`: open -> scheduled -> in_progress -> completed, or cancelled; completed and cancelled are final; starting records `started_at`, completing records `completed_at` and the downtime; corrective orders need a failure mode.
- Migration `0005`: sequence for orders opened in the application (`SIM-MO-A00001` ...), so they never collide with the codes the ETL loads; `ooad_api` may use it.
- Reference query `analytics/sql/kpi/reliability_by_equipment.sql` (MTBF and MTTR per item) and a catalog entry; a pipelines test checks that the rows add up to the fleet values.
- Labour and parts costs are `null` for roles without `costs:read`.
- 34 tests in the backend (16 workflow-rule tests and 18 maintenance API tests: filters, overdue, cost restriction, order codes, 403 for Viewer, Data Analyst and Operations Manager on writes, validation, workflow, reliability against the reference queries, CSV, audit, `ooad_api` role) and 3 in the pipelines.

### Changed

- The reference-query runner moved to `app/db/reference_queries.py`, shared by the dashboard and maintenance modules; `has_permission()` in the auth module replaces the dashboard's own check.
- `python -m ooad_pipelines.kpi` shows the row count of per-item queries.

### Added (phase 4, step 4.5)

- Equipment API (permission `equipment:read`, read-only in the MVP): `GET /api/v1/equipment` (pages, filters by vessel, type, status and criticality, search, sort), `GET /api/v1/equipment/{code}` (simulated normal ranges, latest reading with `ok`/`low`/`high` flags, `health`, open orders), `GET /api/v1/equipment/{code}/readings` (oldest first; default the 30 days up to the latest reading; up to 5,000 points with a `truncated` flag), `GET /api/v1/equipment/export.csv` (also `reports:export`, audited).
- The generator's answer key `injected_anomaly` is never sent by the API; it is kept for measuring the anomaly detection of phase 6.
- `app/core/csv_export.py`, shared by the fleet and equipment exports.
- 18 tests: reading flags against ranges, and 13 equipment API tests (filters, health, default window, limits, invalid windows, 404, CSV and audit, 401, and the module with the `ooad_api` role's rights).

### Fixed

- Database sessions now always use UTC (`-c timezone=UTC`), so timestamps leave the API as `...Z` even if the server's `TimeZone` is not UTC.

### Added (phase 4, step 4.4)

- Fleet API: `GET /api/v1/vessels` (pages, filters by type and status, text search, sort), `GET /api/v1/vessels/{code}` (with equipment count, open orders and current mission), `POST /api/v1/vessels` and `PATCH /api/v1/vessels/{code}` (permission `vessels:write`: Administrator and Operations Manager), `GET /api/v1/vessels/export.csv` (also `reports:export`).
- Every create, update and export is audited; an update records only the changed fields. Status `inactive` sets `is_active` false; there is no delete.
- Shared list rules: `app/core/pagination.py` and `app/domain/listing.py` (allow-listed sort fields, literal `%`/`_` in search, CSV cells that cannot run as spreadsheet formulas).
- `docs/api-conventions.md`: access, lists, writes, errors, numbers and CSV export rules for every module.
- 39 tests: listing rules, CSV injection, and 24 fleet API tests (filters, pages, detail, create and update rules, 403 for Viewer, Data Analyst and Maintenance Analyst on writes, audit content, CSV, and the module running with the `ooad_api` role's rights).

### Added (phase 4, step 4.3)

- Dashboard API (permission `dashboard:read`): `GET /api/v1/dashboard/kpis` (8 cards and overdue orders), `/dashboard/monthly` (trend per calendar month) and `/dashboard/vessels` (one row per vessel), filtered by period and vessel.
- Every number comes from the KPI reference queries in `analytics/sql/kpi`; decimals are sent as JSON strings so they equal the SQL exactly.
- Cost values are hidden (`restricted`, `null`) for roles without `costs:read`.
- Period rules in `app/domain/kpi.py`: default last 12 complete months, end exclusive, at most 5 years, month slices, flag for partial budget months.
- 21 tests: period rules, each card linked to its query, API equal to the reference SQL (whole fleet and one vessel), known values of a small dataset, cost restriction per role, monthly totals, vessel rows, errors, and the dashboard running with the `ooad_api` role's rights.

### Changed

- The backend image now contains `analytics/sql`, through a named build context (`additional_contexts` in `docker-compose.yml`, `--build-context` in CI); the image smoke test checks the files are there.

### Added (phase 4, step 4.2)

- `require_permission()` dependency: 401 when not signed in, 403 when the role lacks the permission; roles reload on every request.
- User administration (Administrator only): `GET /api/v1/users`, `PATCH /api/v1/users/{id}` to change role, activate or deactivate, and unlock. An administrator cannot remove their own access.
- Audit records of updates keep only the changed fields, before and after (`app/domain/audit.py`).
- Migration `0004`: database role `ooad_api` for the running API - read everything, write only users (update), audit_logs (insert), vessels and maintenance_orders (insert, update); no delete, truncate or DDL (ADR-0010).
- `python -m app.cli set-api-db-password` and the one-off `migrate` task in `docker-compose.yml`.
- 41 tests: every endpoint public on purpose or protected (fails if a new endpoint forgets its check), access per role, audit content, self-lockout rule, and statements run as `ooad_api` (allowed ones pass, others get error 42501).

### Changed

- The API container connects as `ooad_api` with `POSTGRES_API_PASSWORD`; migrations run with `docker compose run --rm migrate` instead of `docker compose exec backend alembic ...`.
- The Swagger example of the health 503 response now shows `degraded` / `unavailable`.

### Added (phase 4, step 4.1)

- Sign-in: `POST /api/v1/auth/login` (web app, token in an `HttpOnly`, `Secure`, `SameSite=Strict` cookie), `POST /api/v1/auth/token` (OAuth2 form for Swagger and API clients), `POST /api/v1/auth/logout`, `GET /api/v1/auth/me` (ADR-0009).
- Argon2id password hashing (pwdlib), JWT access tokens (PyJWT, HS256, 60 minutes), password rules in `app/domain/auth.py`.
- Brute-force protection: account locked for 15 minutes after 5 wrong passwords; 5 login attempts per minute per IP (slowapi, 429 with `Retry-After`).
- Same 401 answer for every refused sign-in, with the reason recorded in `audit_logs`; `LOGIN`, `LOGIN_FAILED`, `LOGOUT` and user creation are audited.
- `python -m app.cli create-user` and `create-demo-users` (one account per role, password from `DEMO_USERS_PASSWORD`).
- 39 tests: sign-in rules, hashing and tokens (expired, wrong key, unsigned, wrong type), and 18 API tests against PostgreSQL.

### Changed

- The API refuses to start without a strong `JWT_SECRET_KEY`; `docker-compose.yml` passes it to the backend.
- uvicorn takes the client IP from `X-Forwarded-For` set by nginx, so the rate limit counts browsers, not the proxy.
- `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` default is now 60 (decision D9).
- CI smoke test of the backend image also imports the new libraries and hashes a password.

### Added (phase 3, step 3.4)

- `docs/kpi-catalog.md`: the 8 dashboard KPIs (fleet utilization, total operating cost, budget variance, fuel consumption and fuel per operating hour, estimated CO2, MTBF, MTTR, maintenance compliance) plus overdue orders, each with question, formula, unit, notes and the value for seed 42.
- `analytics/sql/kpi/`: one reference SQL query per KPI, with `:period_start`, `:period_end` and `:vessel_code` parameters.
- `uv run python -m ooad_pipelines.kpi`: runs every reference query, read-only, with optional period and vessel filters.
- 25 tests that run each query on the ETL-loaded database and compare it with a calculation done separately in Python, for the full year, one month and one vessel.

### Added (phase 3, step 3.3)

- ETL (`uv run python -m ooad_pipelines.etl`): reads `data/raw/`, validates every column against a spec that matches the database, removes duplicates, corrects what is certain (code format, dd/mm/yyyy dates, litres instead of m3), imputes missing fuel prices from the month's price, and rejects the rest with the reason.
- Idempotent load into PostgreSQL in one transaction: staging tables filled with `COPY`, then upsert on natural keys that leaves unchanged rows alone; generated cost lines are replaced, manual ones never touched (ADR-0008).
- Every run is logged in `etl_runs`, including failed runs.
- Quality report in `data/processed/`: `quality_report.md` and `.json`, `issues.csv`, `rejected/<file>.csv`, plus a reconciliation of fuel records and completed orders against the cost ledger.
- `--dry-run` to check files and write the report without touching the database.
- 24 ETL tests: every planted problem gets the expected outcome and fixes restore the original value; clean files raise no issue; allowed values match the database `CHECK` constraints; load tests in a throwaway database (`ooad_test_etl`) cover counts, a second run that changes nothing, the run log, a failed run that writes nothing, and manual cost lines left untouched.
- `docs/etl.md` and ADR-0008.

### Changed

- CI job "Pipelines" now has a PostgreSQL 18 service and runs the ETL tests and a dry run.

### Added (phase 3, step 3.2)

- Synthetic data generator (`pipelines/`, run with `uv run python -m ooad_pipelines.generate --seed 42`): one simulated year for 24 fictitious vessels, written as 8 CSV files plus `manifest.json` to `data/raw/`. Vessels, equipment, missions, fuel records, sensor readings, maintenance orders, cost ledger and monthly budgets all come from one daily plan per vessel, so they agree with each other.
- Planted facts for later analysis (dry docks, a laid-up vessel, a vessel with 18% higher fuel use, 45 failures and 25 early warnings with drifting readings) and 430 planted data problems listed in `injected_issues.csv` for the ETL to handle (`--clean` turns them off).
- 25 generator tests: byte-identical output for the same seed, codes match migration `0003`, cross-table consistency and database rules, planted problems at the listed rows.
- `docs/simulation-assumptions.md`: what is simulated, the rules and their limits.
- CI job "Pipelines - lint and generator tests"; Dependabot also watches `pipelines/`.

### Added (phase 3, step 3.1)

- ORM models for the 20 tables, one `models.py` per module (`auth`, `fleet`, `equipment`, `maintenance`, `fuel`, `costs`, `missions`, `alerts`, `audit`, `etl`).
- Migration `0002`: core data model with `CHECK` constraints, foreign keys, indexes (including partial indexes), identity primary keys, a generated fuel cost column, an `EXCLUDE` constraint that prevents overlapping missions per vessel, and an append-only trigger on `audit_logs`.
- Migration `0003`: reference data - 5 roles, 19 permissions and the role-permission matrix, 5 vessel types, 6 equipment types with simulated ranges, 4 maintenance types, 7 cost categories, 6 mission types.
- `docs/data-dictionary.md`, generated from the models (`uv run python -m app.db.data_dictionary`), with a test that fails when it is out of date.
- Schema integration tests that try to break each business rule directly in PostgreSQL, and a check that models and migrations describe the same schema.
- ADR-0007: business rules enforced in the database.

### Changed

- Integration tests use separate throwaway databases (`ooad_test_schema`, `ooad_test_migrations`).
- Vessel type `OSV` from the planning document became `OSRV` (Oil Spill Response Vessel), which says what the vessel does.

### Fixed

- Backend image pinned back to `python:3.14-slim`. With 3.15, uv downloaded a separate Python 3.14 into root's home during the build, which the non-root `appuser` could not access, so the container never became healthy.

### Changed

- CI Docker job runs smoke tests inside the built images (Python version and imports as the non-root user; frontend build files present).
- Dependabot ignores Python minor/major and Node major image upgrades; runtime upgrades are manual decisions.
- Dependencies updated by Dependabot: FastAPI 0.168, `@types/node` 26, `actions/checkout` v7, `actions/setup-node` v7.

### Added

- GitHub Actions CI (`.github/workflows/ci.yml`): backend lint and tests with a PostgreSQL 18 service, frontend type check, tests and build, Docker image builds, Gitleaks secret scan.
- Dependabot configuration for uv, npm, GitHub Actions and Docker.
- `REQUIRE_DATABASE=1` makes integration tests fail instead of skip when the database is missing (used in CI).
- CI badge in both READMEs.
- React frontend (`frontend/`): Vite 8, React 19, TypeScript 7, Tailwind CSS 4 with the OOAD palette, TanStack Query, Lucide icons.
- Landing page with a System status card that polls `/api/v1/health` and shows healthy, degraded and unreachable states.
- Frontend component tests (Vitest + Testing Library).
- Frontend `Dockerfile` (Node build stage + unprivileged nginx), `nginx.conf` with `/api` proxy, security and cache headers; `frontend` service in Docker Compose on port 8080.
- Configurable CORS in the backend (`CORS_ORIGINS`), with a test.
- ADR-0006: same-origin API through a proxy.
- Alembic migrations (`backend/alembic.ini`, `backend/migrations/`), reading the database URL from the application settings.
- Migration `0001`: `btree_gist` extension and `analytics` schema.
- `Base` declarative class with a naming convention for constraints and indexes.
- Migration tests: single-head check, and upgrade/downgrade round trip on a disposable `ooad_test` database.
- `docs/testing.md`.
- FastAPI backend skeleton (`backend/`): typed settings from environment variables, SQLAlchemy engine and session, `GET /api/v1/health` returning 200 or 503 depending on the database.
- Backend `pyproject.toml` and `uv.lock` (FastAPI 0.149, SQLAlchemy 2.1, psycopg 3, Pydantic Settings), Ruff and Pytest configuration.
- API tests with a faked database and integration tests against the real PostgreSQL.
- Backend `Dockerfile` (non-root user, image health check) and `backend` service in Docker Compose, started only after the database is healthy.
- `docker-compose.yml` with PostgreSQL 18, a named volume, a health check and a port bound to `127.0.0.1`.
- `POSTGRES_HOST_PORT` in `.env.example`.
- `docs/installation.md` for Windows, including virtualization troubleshooting.
- Repository skeleton following the approved layout.
- Project context files: `PROJECT_CONTEXT.md`, `PROJECT_STATUS.md`, `ROADMAP.md` and a development guide (now `docs/development-guide.md`).
- English and Portuguese READMEs with the simulated-data disclaimer.
- Architecture document and ADRs 0001 to 0005.
- `.gitignore`, `.gitattributes` (LF line endings), `.editorconfig` and `.env.example`.
- MIT license.
