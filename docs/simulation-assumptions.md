# Simulation assumptions

> **All data in this project is simulated.** The fleet, the vessel names, the bases, the
> offshore units, the manufacturers and every number below were invented for a portfolio
> project. None of them is real data from any company, and none is an official industry,
> manufacturer or regulatory parameter. The values were chosen to look plausible and stay
> consistent with each other, nothing more.

The generator lives in `pipelines/ooad_pipelines/generators/`. This document explains what it
simulates and why, so the numbers in dashboards and KPIs can be traced back to a rule.

## How to run

From `pipelines/`:

```powershell
uv run python -m ooad_pipelines.generate --seed 42
```

Output goes to `data/raw/` (ignored by git). Options: `--seed N`, `--output FOLDER`, and
`--clean` to skip the planted data problems.

## Reproducibility

- Same seed and settings give **byte-identical files** (a test checks this).
- The period is fixed: **2025-12-01 to 2026-11-30**, and the export moment (`as_of`) is
  **2026-12-01 00:00 UTC**. The output never depends on the day the generator runs.
- Each part of the simulation (fleet, missions, equipment, readings, fuel, costs, data
  problems, HSE) has its own random stream, derived from the seed. Changing how one part works
  does not reshuffle the others. Adding HSE (step 7.6) left every other file byte-identical.
- `manifest.json` records the settings, the row count and SHA-256 checksum of each file, the
  planted facts and the planted data problems.

## Files

| File | Rows (seed 42) | Grain |
| --- | ---: | --- |
| `vessels.csv` | 24 | one vessel |
| `equipment.csv` | 150 | one item on one vessel |
| `missions.csv` | 473 | one mission |
| `fuel_records.csv` | 9,464 | vessel, day, operating mode (includes 40 planted duplicates) |
| `equipment_readings.csv` | ~67,500 | one sensor reading (includes 150 planted duplicates) |
| `maintenance_orders.csv` | 466 | one work order |
| `operational_costs.csv` | ~11,400 | one ledger line |
| `cost_budgets.csv` | 2,016 | vessel, cost category, month |
| `hse_worked_hours.csv` | 288 | vessel, month |
| `hse_events.csv` | 1,065 | one reported HSE event |
| `injected_issues.csv` | 430 | one planted data problem |

Files link to each other through codes (`SIM-PSV-01`, `SIM-PSV-01-ME1`, `SIM-MS-0001`,
`SIM-MO-00001`, `SIM-HSE-00001`), not database ids. The ETL (step 3.3) turns codes into ids.

## Fleet

- 24 vessels: 10 PSV, 6 AHTS, 3 RSV, 3 OSRV, 2 CREW. Codes follow `SIM-<type>-<nn>`.
- Names are an adjective plus a seabird (for example "Austral Cormorant"), picked from fixed
  lists. A fake-data library was not used for names, so no real company or person name can
  appear by chance.
- Size, fuel capacity and crew are drawn from a simulated range per vessel type.
- Each vessel has a fuel efficiency factor (normal around 1.0, sd 0.06, limited to 0.88-1.15).
- 4 vessels spend 14-28 days in dry dock. 1 PSV is laid up (out of service) for the last
  45-75 days. Neither has missions, fuel use or sensor readings in those periods.

## Missions

- Each vessel type does its own kind of work: PSV supply, AHTS anchor handling, towing and
  supply, RSV ROV support, OSRV standby and rescue, CREW crew transfer.
- Missions run back to back with 4-14 days in port between them, never overlap and never fall
  in a dry dock.
- Status is the one seen at `as_of`: completed, in progress, planned (starts after `as_of`) or
  cancelled (about 3%).
- Actual dates: a mission starts 0-8 h after its planned start and ends between 6 h early and
  20 h late (uniform), so about three in four end after the plan. This makes the on-time KPI
  low on purpose (about 23%); it shows the KPI working, not a real fleet's performance.
- Mission cost means **direct cost**: services and logistics bought for that mission. Fuel,
  crew and maintenance have their own cost lines. Actual cost is the estimate times a factor
  (mean 1.04, sd 0.08).

## Daily plan and fuel

Every vessel has a plan with one entry per day: on a mission, in port, in dry dock or laid up.
Fuel, equipment run hours, readings, maintenance windows and costs all come from this plan,
which is why they agree with each other.

- A mission day is split into operating modes: transit on the first and last day, then the
  mode of the work (dynamic positioning, standby or transit). Port days are 24 h in port.
  The hours of one vessel-day always add up to 24.
- Fuel = rate for the vessel type and mode (m³/h) x hours x vessel efficiency x random noise
  (sd 5%). The rates are in `catalog.py`.
- Fuel price: one price per month, a random walk between 650 and 780 USD/m³.
- **Planted fact:** one PSV burns 18% more fuel from a date in the middle of the period
  (`planted_facts.fuel_deviation` in the manifest). Fuel-efficiency analysis should find it.

## Equipment, readings and maintenance

- 6 items per vessel (2 main engines, 2 generators, 1 pump, plus a compressor, hydraulic unit
  or towing winch by vessel type); AHTS have a seventh item.
- Daily run hours follow the plan: main engines run while at sea, generators also in port,
  nothing runs in dry dock or while laid up, and nothing runs while under repair.
- **Health events** (`planted_facts.health_events`): 45 failures and 25 early warnings. Before
  each one, readings drift for 4-12 days: temperature and vibration go up, pressure goes down.
  A failure opens a corrective order at once. An early warning opens a predictive order that
  is planned 12-72 hours later. A few events fall on the last days, so the export has work in
  progress and equipment in `failed` or `degraded` state.
- About 0.5% of readings are single spikes (sensor glitch or short transient).
- `injected_anomaly = true` marks readings inside a drift window or with a spike. It is the
  answer key for anomaly detection, not something a real sensor would send.
- Preventive orders open when run hours since the last service pass the type's interval, and
  are done on the next day in port or in dry dock. Some recent ones are left open on purpose,
  so there is overdue work to report.
- Main engines and generators get one inspection a year.
- Labour costs 95 USD per technician hour (1-3 technicians). Parts cost depends on the kind of
  order and the equipment type.

## Costs and budgets

The ledger (`operational_costs.csv`) is the single source of cost totals:

| Category | Rule |
| --- | --- |
| FUEL | One line per fuel record, equal to consumption x price (same formula as the database column). |
| MAINTENANCE | One line per completed order: labour + parts. |
| LOGISTICS / SERVICES | A mission's actual direct cost, 40% logistics and 60% services, booked on the day it ends. A cancelled mission books its mobilisation cost as services. |
| CREW | Per vessel and month: crew capacity x 80% aboard (50% in dry dock, 15% laid up) x 450 USD per person per day. |
| OPERATIONS | Port dues of 350 USD per day in port, plus 25,000 USD a month of head office overhead with no vessel (`CC-HQ`). |
| EQUIPMENT | 2-4 spare part purchases per vessel per year, 5,000-60,000 USD each. |

Tests check that the fuel lines add up to the fuel records, that maintenance lines match the
completed orders and that logistics plus services match each mission's actual cost.

**Budgets:** one per vessel, category and month (24 x 7 x 12 = 2,016). Each is one twelfth of
the year's simulated spend for that vessel and category, +/- 8%. This is a simplification: a
real budget is set before the year starts. It keeps budget and actual on the same scale, so
the monthly variance shows the events of the year (dry docks, failures, the laid-up vessel).

## Health, safety and environment (HSE)

> These are simulated assumptions chosen to give plausible volumes for a portfolio project.
> They are **not** statistics of any real fleet, company, classification society or
> regulator, and the resulting rates must not be read as benchmarks.

- **Worked hours.** Each day, the people on board are the vessel's crew capacity times a share
  that depends on what the vessel does: 85-100% on a mission, 60-80% in port, 20-30% in dry
  dock, nobody on a laid-up vessel. Each person works one 12-hour shift a day. Summed per
  vessel and month in `hse_worked_hours.csv` (person-days and hours). On seed 42 the fleet
  works about 2.2 million hours in the year.
- **Events.** For each vessel, day and type, a Poisson draw whose mean follows the hours
  worked that day and a base rate per 200,000 worked hours: observations 60, near misses 15,
  first aid 3, medical treatment 1.2, lost-time injuries 0.5, property damage 1.5,
  environmental 0.6. Each vessel gets its own factor (around 1, from 0.6 to 1.6); one vessel
  (the planted **hotspot**, `SIM-RSV-01` on seed 42) reports 2.5 times more.
- **Severity.** Observations and first aid are low, medical treatment medium, lost-time
  injuries high; near misses are rated by what could have happened (mostly low), property
  damage and environmental events mostly low or medium. A lost-time injury has 2 or more lost
  days (geometric, at most 90).
- **Links.** An event during a mission names the mission; property damage, environmental
  events and about 30% of near misses name a piece of equipment of the vessel.
- **Investigation.** An event is closed 2-10 days later (low), 7-30 (medium) or 20-60 (high).
  If that falls after the export moment, it is still open.
- On seed 42: 787 observations, 183 near misses, 31 first aid, 14 medical treatment, 10
  lost-time injuries, 32 property damage and 8 environmental events; 24 still open.
- Titles come from a short fixed list per type; descriptions say the record is simulated.
- No data problems are planted in the HSE files.

## Planted data problems

By default, the generator damages a small number of rows so the ETL has realistic problems to
handle ([etl.md](etl.md) explains what the ETL does with each one). Each one is listed in `injected_issues.csv` with its file, row (counted from 1, header
not counted), column, original value and planted value. Each row has at most one problem.

| File | Problem | Rows |
| --- | --- | ---: |
| fuel_records | exact duplicate row | 40 |
| fuel_records | missing fuel price | 25 |
| fuel_records | negative consumption | 8 |
| fuel_records | more than 24 hours in one record | 6 |
| fuel_records | consumption in litres instead of m³ | 10 |
| fuel_records | vessel code in lower case or with spaces | 60 |
| fuel_records | date as dd/mm/yyyy | 30 |
| equipment_readings | exact duplicate row | 150 |
| equipment_readings | missing temperature | 80 |
| equipment_readings | equipment code that does not exist | 12 |
| operational_costs | negative amount | 5 |
| operational_costs | vessel code that does not exist | 4 |

## Known limitations

- Budgets are derived from the simulated actuals (see above).
- Weather, sea state, cargo volumes and charter rates are not simulated.
- Equipment does not age within the period: failure risk does not depend on run hours.
- HSE events do not depend on equipment failures, weather or the type of mission; only on
  the hours worked and the vessel.
- One fuel type (marine gas oil) and one currency (USD).
- Output was checked byte for byte on Linux and Windows (same SHA-256 checksums for seed 42).
  Other platforms have not been checked.
