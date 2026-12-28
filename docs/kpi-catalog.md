# KPI catalog

> **All values come from simulated data.** The formulas follow common industry practice, but
> the numbers describe a fictitious fleet. They are not benchmarks for any real company or
> vessel. The one external parameter, the CO2 emission factor, is cited where it is used.

Each KPI has one reference SQL query in `analytics/sql/kpi/`. The dashboard (phase 4) and
Power BI (phase 5) must give the same value as that query for the same filters. Tests in
`pipelines/tests/integration/test_kpi_reference.py` run every query on the loaded data and
compare it with a calculation done separately in Python.

## How to run

From `pipelines/`, on the database in `.env` (read-only):

```powershell
uv run python -m ooad_pipelines.kpi                                   # full year, whole fleet
uv run python -m ooad_pipelines.kpi --start 2026-03-01 --end 2026-04-01 --vessel SIM-PSV-03
```

## API

The dashboard endpoints (permission `dashboard:read`) run these same queries:

| Endpoint | What it returns |
| --- | --- |
| `GET /api/v1/dashboard/kpis` | The 8 cards with their value and the query's other columns, plus overdue orders at the period end |
| `GET /api/v1/dashboard/monthly` | Per calendar month: utilization, fuel, CO2 and, with `costs:read`, cost, actual and budget |
| `GET /api/v1/dashboard/vessels` | Per vessel: utilization, fuel, fuel per hour and, with `costs:read`, cost and budget variance |
| `GET /api/v1/maintenance/reliability` | Fleet MTBF and MTTR (`mtbf.sql`, `mttr.sql`) and the per-item rows (`reliability_by_equipment.sql`); permission `maintenance:read` |
| `GET /api/v1/fuel/summary` | Fuel, hours at sea, fuel per hour and CO2 (`fuel_consumption.sql`, `co2_emissions.sql`) plus fuel per operating mode (`fuel_by_mode.sql`); permission `fuel:read` |
| `GET /api/v1/fuel/daily` | One row per day with fuel records (`fuel_by_day.sql`), at most 366 days; permission `fuel:read` |
| `GET /api/v1/fuel/monthly` | Per calendar month: `fuel_consumption.sql` and `co2_emissions.sql`; permission `fuel:read` |
| `GET /api/v1/costs/summary` | Total cost (`total_operating_cost.sql`) split by category, vessel and cost center (`cost_by_*.sql`); permission `costs:read` |
| `GET /api/v1/missions/performance` | Completed missions: on time, average delay and, with `costs:read`, cost variance (`mission_performance.sql`), plus one row per mission type (`missions_by_type.sql`); permission `missions:read` |
| `GET /api/v1/hse/summary` | HSE rates of the period (`hse_rates.sql`), month by month (`hse_monthly.sql`) and per vessel (`hse_by_vessel.sql`), plus days since the last lost-time injury and open investigations; permission `hse:read` |
| `GET /api/v1/costs/monthly` | Per calendar month: total cost and `budget_variance.sql`, plus the variance of the whole period; permission `costs:read` |

Parameters: `start` (inclusive), `end` (exclusive), `vessel_code`. Without them, the period is
the last 12 complete months. Numbers are JSON strings (`"54.5"`) so no digit is lost. Roles
without `costs:read` (Viewer) get cost cards with `"restricted": true` and `null` values. A test
in `backend/tests/integration/test_dashboard_api.py` checks that each card equals its query.

## Common rules

- **Period:** `:period_start` inclusive, `:period_end` exclusive, both dates. All times are UTC.
- **Vessel filter:** `:vessel_code`; `NULL` means the whole fleet.
- **No data:** a ratio with nothing to divide by returns `NULL` (shown as "-"), never 0.
- **Money:** USD, `NUMERIC`, rounded only in the final value.
- **Parameters** use the `:name` style, which SQLAlchemy `text()` accepts as is.

## Dashboard cards (MVP)

| # | KPI | Unit | Better when | Seed 42, full year, whole fleet |
| ---: | --- | --- | --- | ---: |
| 1 | [Fleet utilization](#fleet-utilization) | % | higher | 54.5 |
| 2 | [Total operating cost](#total-operating-cost) | USD | lower | 168,742,730.14 |
| 3 | [Budget variance](#budget-variance) | % | close to 0 | -0.34 |
| 4 | [Fuel consumption](#fuel-consumption) | m3 (and m3/h) | lower | 61,253.008 (0.5117 m3/h) |
| 5 | [CO2 emissions](#co2-emissions) | t CO2 | lower | 166,920.6 |
| 6 | [MTBF](#mtbf) | h | higher | 9,410.1 |
| 7 | [MTTR](#mttr) | h | lower | 42.2 |
| 8 | [Maintenance compliance](#maintenance-compliance) | % | higher | 85.5 |

Supporting KPIs for the maintenance module: [Overdue orders](#overdue-orders) (8 at 2026-12-01) and
[Reliability by equipment](#reliability-by-equipment) (MTBF and MTTR per item). Fuel and cost
reports use the [fuel and cost breakdowns](#fuel-and-cost-breakdowns).

The values in the table are what the queries return for seed 42 after the ETL. They change
with the seed and with the generator's rules.

## Fleet utilization

- **Question:** how much of the fleet's time went into paid work?
- **Formula:** mission hours in the period / (vessels x hours in the period) x 100.
- **Mission hours:** completed and in-progress missions, from actual start to actual end (or
  planned end while still running), cut to the period. Planned and cancelled missions do not count.
- **Notes:** the denominator counts every vessel, including one laid up or in dry dock, because
  an idle asset is exactly what this KPI should show.
- **SQL:** `analytics/sql/kpi/fleet_utilization.sql`

## Total operating cost

- **Question:** how much did the operation cost?
- **Formula:** sum of `operational_costs.amount` with `incurred_on` in the period.
- **Notes:** includes every category (fuel, maintenance, crew, logistics, equipment, services,
  operations). With a vessel filter, head office lines (no vessel) are left out.
- **SQL:** `analytics/sql/kpi/total_operating_cost.sql`

## Budget variance

- **Question:** did we spend more or less than planned?
- **Formula:** (actual - budget) / budget x 100. Positive means over budget.
- **Actual:** cost lines tied to a vessel. Head office overhead has no budget, so it is left out
  of both sides.
- **Notes:** use whole months; budgets are monthly. The simulated budgets are derived from the
  simulated year (see `docs/simulation-assumptions.md`), so the yearly variance is close to 0
  and the monthly variance carries the information.
- **SQL:** `analytics/sql/kpi/budget_variance.sql`

## Fuel consumption

- **Question:** how much fuel did we burn, and how efficiently?
- **Formulas:** total = sum of `fuel_consumed_m3`; rate = fuel at sea / hours at sea (m3/h).
- **Hours at sea:** transit, dynamic positioning and standby. Port time is in the total but
  not in the rate, so a vessel waiting alongside does not look efficient.
- **SQL:** `analytics/sql/kpi/fuel_consumption.sql`

## CO2 emissions

- **Question:** how much CO2 did the fuel produce?
- **Formula:** fuel (m3) x 0.85 t/m3 x 3.206 t CO2 / t fuel.
- **3.206:** default emission factor for diesel/gas oil (ISO 8217 grades DMX to DMB) in
  Regulation (EU) 2015/757 (EU MRV), Annex I.
- **0.85 t/m3:** marine gas oil density, a **project assumption**. Real reporting uses the
  density on each bunker delivery note.
- **Notes:** an estimate for analysis, not an emissions report.
- **SQL:** `analytics/sql/kpi/co2_emissions.sql`

## MTBF

- **Question:** how long does equipment run, on average, between failures?
- **Formula:** equipment run hours in the period / corrective orders opened in the period.
- **Run hours:** for each item, highest minus lowest hour-meter reading inside the period.
  Hours before the first or after the last reading in the period are not counted.
- **Notes:** a fleet MTBF mixes engines, pumps and winches. Filter by vessel, or later by
  equipment type, for a sharper view. `NULL` when there was no failure.
- **SQL:** `analytics/sql/kpi/mtbf.sql`

## MTTR

- **Question:** how long does a repair take?
- **Formula:** average `downtime_hours` of corrective orders completed in the period.
- **Notes:** an order in progress at the end of the period counts in the period it is completed.
- **SQL:** `analytics/sql/kpi/mttr.sql`

## Maintenance compliance

- **Question:** is planned maintenance done on time?
- **Formula:** preventive orders due in the period and completed on or before their due date /
  preventive orders due in the period x 100.
- **Notes:** read it after the period has ended, or orders due in the last days look late.
- **SQL:** `analytics/sql/kpi/maintenance_compliance.sql`

## Overdue orders

- **Question:** how much maintenance is late right now?
- **Formula:** orders open, scheduled or in progress with `due_date` before `:as_of`.
- **Notes:** a snapshot at one date, not a total over a period.
- **SQL:** `analytics/sql/kpi/overdue_orders.sql`

## Reliability by equipment

- **Question:** which equipment fails most, and how long do its repairs take?
- **Formula:** the MTBF and MTTR definitions above, computed per equipment item.
- **Notes:** one row per item in scope, including items without failures (MTBF `NULL`). The
  fleet values are the rows added up (run hours, failures, repairs), not the average of the
  per-item MTBF. Sorted by failures, then MTTR. A test checks that the rows add up to the fleet.
- **SQL:** `analytics/sql/kpi/reliability_by_equipment.sql`

## Fuel and cost breakdowns

These queries split a KPI above into rows. They add no new formula: each one repeats the
definition of the KPI it splits, and a test checks that the rows add up to that KPI.

| Query | One row per | Adds up to |
| --- | --- | --- |
| `fuel_by_day.sql` | day with fuel records | `fuel_consumption.sql` (fuel, hours at sea); each day equals `fuel_consumption.sql` and `co2_emissions.sql` run for that day |
| `fuel_by_mode.sql` | operating mode (transit, dp_operation, standby, port), also modes without records | `fuel_consumption.sql` (fuel); the hours include port hours |
| `cost_by_category.sql` | cost category, also categories without costs | `total_operating_cost.sql` |
| `cost_by_vessel.sql` | vessel with costs, plus one row with `vessel_code` `NULL` for head office lines (whole fleet only) | `total_operating_cost.sql` |
| `cost_by_cost_center.sql` | cost center with costs (e.g. `CC-PSV`, `CC-HQ`) | `total_operating_cost.sql` |

- **Shares:** `share_pct` is the row's part of the period total, rounded to 2 decimals, so the
  shares can add up to 99.99 or 100.01.
- **Fuel per hour by mode:** `fuel_m3_per_hour` divides the mode's fuel by its own hours. It is
  not the fleet KPI, which leaves time in port out.
- **SQL:** `analytics/sql/kpi/fuel_by_day.sql`, `fuel_by_mode.sql`, `cost_by_category.sql`,
  `cost_by_vessel.sql`, `cost_by_cost_center.sql`

## Mission performance

- **Question:** do missions finish when planned, and do they cost what was estimated?
- **Formula:** completed missions whose `actual_end` falls in the period.
  - On time % = missions with `actual_end` on or before `planned_end` / completed missions x 100.
  - Average delay = mean of the hours past `planned_end`, counting 0 for missions on time.
  - Cost variance % = (sum of actual cost - sum of estimated cost) / sum of estimated cost x 100.
- **Notes:** planned, in-progress and cancelled missions are left out; a cancelled mission spent
  part of its estimate and would make the variance look better than it is. The simulated fleet
  finishes most missions a few hours late on purpose (`docs/simulation-assumptions.md`); the
  figure is not a target for any real operation. `missions_by_type.sql` gives one row per
  mission type, also types without completed missions, and adds up to the fleet row.
- **SQL:** `analytics/sql/kpi/mission_performance.sql`, `missions_by_type.sql`

## HSE rates

- **Question:** how often do people get hurt, or nearly hurt, for the hours they work?
- **Formula:** events that occurred in the period x 200,000 / hours worked in the months of the
  period. 200,000 hours is a common convention for safety rates (about 100 people working a full
  year); it only sets the scale.
  - Recordable injury rate = (medical treatment + lost-time injuries) x 200,000 / hours.
    First aid is not recordable.
  - Lost-time injury rate = lost-time injuries x 200,000 / hours.
  - Near-miss rate = near misses x 200,000 / hours. More reported near misses usually means
    more reporting, not more danger: read it next to the injury rates.
- **Days since a lost-time injury:** whole days from the latest one (up to now, UTC) to today,
  whatever the period chosen; for one vessel, that vessel's latest.
- **Notes:** hours come from `hse_worked_hours` (people on board each day x 12 h, simulated:
  `docs/simulation-assumptions.md`). Monthly rates do not average to the period's rate; divide
  the sums. A vessel with few hours gets a high rate from a single injury. All figures come from
  simulated data and are **not** benchmarks for any real fleet.
- **SQL:** `analytics/sql/kpi/hse_rates.sql`, `hse_monthly.sql`, `hse_by_vessel.sql`

## Not in the MVP

Ideas for later phases: availability (needs a history of vessel status), cost per operating day,
fuel per nautical mile, and MTBF by equipment type.
