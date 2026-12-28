# ADR-0013: Phase 7 - read-only missions, rule-based alerts, simulated HSE

- **Status:** Accepted
- **Date:** 2026-12-23 (decisions), 2026-12-28 (phase closed)

## Context

Phase 7 is optional. Its gate: missions, HSE, alerts and audit screens navigable and tested,
plus advanced reports. The data already had missions (473 on seed 42), an empty `alerts` table
and an append-only `audit_logs`; it had nothing about safety. The project rules still apply: no
fake implementations, simulated data labelled as such, no simulated value presented as an
industry figure, no autonomous decisions, evidence before saying something works.

## Decision

Approved by the owner on 2026-12-23 (decisions D21 to D23):

- **D21 - Missions are read only in the application.** They come from the pipeline. The API
  lists them, shows one, computes performance (on time %, delay, cost variance; reference query
  `mission_performance.sql`) and a timeline per vessel. It has no endpoint to create or change a
  mission. A mission still open after its planned end is flagged late; the timeline does not
  stretch it to today, because the simulated export (2026-12-01) is older than today and the
  bar would cover the vessel's next mission.
- **D22 - Alerts are raised by four fixed rules, run as a command after the ETL**, not by a
  scheduler inside the API: sensor anomaly episodes, budget overruns of the last 3 closed months,
  overdue maintenance orders, failed equipment (`analytics/sql/alerts/`,
  `python -m ooad_pipelines.alerts`). Each occurrence has a key unique per rule (migration 0008),
  so a second run raises nothing. Rules resolve what they can prove is over; anything a person
  acknowledged or resolved is never changed; nothing is deleted. People acknowledge and resolve
  alerts in the portal (`alerts:write`, audited). The API role can update alerts but not insert
  or delete them. Thresholds are choices of this project, documented as such (docs/alerts.md).
- **D23 - Advanced reports are CSV exports plus a Power BI page.** CSV for missions, alerts, HSE
  events and the audit log (each download audited), and a fifth Power BI page "Missions & HSE"
  on three more star views (migration 0011), checked against the reference queries.

Taken while building, within these decisions:

- **HSE is simulated from each vessel's daily plan** (migration 0009, `generators/hse.py`, its
  own random stream so no other generated file changed): hours worked (people on board x 12 h)
  and events at rates per 200,000 hours that are assumptions of the simulation, with one planted
  hotspot vessel. Rates are labelled "no benchmark" everywhere they appear.
- **A new permission `hse:read`** (migration 0010) for every role, instead of reusing another,
  so the route permission test keeps one permission per module.
- **The audit page is for `audit:read` only** (Administrator), read only; the trail stays
  append-only in the database.

## Consequences

- Six more pages in the portal (missions list, detail, timeline, performance; alerts; HSE rates
  and events; audit log), 4 migrations (0008 to 0011), 6 more reference queries, 4 alert rules.
- Every number on the new pages comes from a reference query or a view proven equal to one, and
  the Power BI measures were checked in DAX against the same values (docs/bi.md).
- Missions cannot be planned in the portal; that would need its own workflow and decision.
- The alert command must be run after each data load; nothing raises alerts on its own.
- HSE figures depend entirely on simulation assumptions (docs/simulation-assumptions.md).
