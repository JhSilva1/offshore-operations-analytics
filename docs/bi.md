# Business intelligence: star schema and Power BI

Last reviewed: 2026-12-18 · Covers: phase 5 (done)

> All data is simulated. No value here is an official industry parameter.

The BI layer reads a star schema of views in the PostgreSQL `analytics` schema (migration
0006). Power BI Desktop connects as `ooad_readonly`, which can read these views and nothing
else. Decisions and trade-offs: [ADR-0011](decisions/ADR-0011-star-schema-views-and-power-bi.md).

## Model

```mermaid
erDiagram
    dim_date ||--o{ fact_vessel_day : date
    dim_date ||--o{ fact_fuel : date
    dim_date ||--o{ fact_cost : date
    dim_date ||--o{ fact_maintenance_order : "opened_date (due_date, completed_date)"
    dim_date ||--o{ fact_equipment_run : date
    dim_vessel ||--o{ fact_vessel_day : vessel_id
    dim_vessel ||--o{ fact_fuel : vessel_id
    dim_vessel ||--o{ fact_cost : vessel_id
    dim_vessel ||--o{ fact_maintenance_order : vessel_id
    dim_vessel ||--o{ fact_equipment_run : vessel_id
    dim_equipment ||--o{ fact_maintenance_order : equipment_id
    dim_equipment ||--o{ fact_equipment_run : equipment_id
    dim_cost_category ||--o{ fact_cost : cost_category_id
    dim_date ||--o{ fact_mission : actual_end_date
    dim_date ||--o{ fact_hse_event : date
    dim_date ||--o{ fact_hse_hours : month
    dim_vessel ||--o{ fact_mission : vessel_id
    dim_vessel ||--o{ fact_hse_event : vessel_id
    dim_vessel ||--o{ fact_hse_hours : vessel_id
```

Every date is a UTC calendar date, whatever the time zone of the session reading the view.
Decimal columns keep full precision; rounding belongs to the report.

### Dimensions

| View | One row per | Columns |
| --- | --- | --- |
| `dim_date` | day, whole calendar years around the data | `date`, `year`, `quarter`, `month`, `month_start`, `year_month`, `month_label`, `day_of_month`, `iso_weekday` |
| `dim_vessel` | vessel | `vessel_id`, `vessel_code`, `vessel_name`, `vessel_type_code`, `vessel_type_name`, `status`, `home_port`, `build_year`, `deadweight_t`, `is_active` |
| `dim_equipment` | equipment item | `equipment_id`, `equipment_code`, `equipment_name`, `equipment_type_code`, `equipment_type_name`, `manufacturer`, `criticality`, `status`, `vessel_code` |
| `dim_cost_category` | cost category | `cost_category_id`, `cost_category_code`, `cost_category_name` |

### Facts

| View | One row per | Measures it holds |
| --- | --- | --- |
| `fact_vessel_day` | vessel and day | `available_hours` (24), `mission_hours` (time on completed or in-progress missions, cut at the day's edges) |
| `fact_fuel` | fuel record | `operating_hours`, `fuel_consumed_m3`, `co2_estimated_t`, `fuel_cost_usd`, `distance_nm`; `operating_mode`, `is_at_sea` |
| `fact_cost` | actual cost line, or monthly budget of a vessel and category | `amount_usd`; `amount_type` (`actual` or `budget`), `cost_center`, `source`; budgets are dated on the 1st and have no cost center; head office lines have no vessel |
| `fact_maintenance_order` | maintenance order | `downtime_hours`, `labor_cost_usd`, `parts_cost_usd`; `opened_date`, `due_date`, `completed_date`, `is_corrective`, `is_preventive`, `is_completed_on_time`, `status`, `priority` |
| `fact_equipment_run` | equipment reading that has an earlier one | `run_hours` (hour-meter rise since the earlier reading); `date`, `previous_date` |
| `fact_mission` | mission (migration 0011) | `delay_hours` and costs; `actual_end_date`, `is_completed`, `is_on_time`, `mission_type_code`, `status` |
| `fact_hse_event` | HSE event (0011) | `lost_days`; `date`, `event_type`, `severity`, `is_recordable`, `is_lost_time`, `is_near_miss`, `status` |
| `fact_hse_hours` | vessel and month (0011) | `worked_hours`, `person_days`; `month` (first day, joins `dim_date`) |

Added up from the views, mission performance (on time %, average delay, cost variance) and the
HSE rates (recordable, lost-time, near miss) equal their reference queries for the same
scenarios and time zones (`pipelines/tests/integration/test_star_schema.py`).

## The 8 dashboard KPIs over the views

Each KPI adds up over whole UTC days. For a period from `start` (inclusive) to `end`
(exclusive) and, optionally, one vessel, it equals the reference query in
`analytics/sql/kpi/`. `pipelines/tests/integration/test_star_schema.py` checks this for the full
year, one month, one vessel over a year and one vessel over a quarter, as `ooad_readonly` and in
two time zones other than UTC.

| KPI | Over the views |
| --- | --- |
| Fleet utilization (%) | 100 × sum of `mission_hours` / sum of `available_hours` in `fact_vessel_day` |
| Total operating cost (USD) | sum of `amount_usd` in `fact_cost` where `amount_type = 'actual'` (with a vessel filter, head office lines drop out) |
| Budget variance (%) | 100 × (actual − budget) / budget, from `fact_cost` rows that have a vessel |
| Fuel consumption (m³) | sum of `fuel_consumed_m3` in `fact_fuel` |
| CO₂ estimated (t) | sum of `co2_estimated_t` in `fact_fuel` (0.85 t/m³ assumed density × 3.206, EU MRV default factor) |
| MTBF (h) | sum of `run_hours` in `fact_equipment_run` with both `previous_date` and `date` in the period / count of corrective orders by `opened_date` |
| MTTR (h) | average `downtime_hours` of completed corrective orders, by `completed_date` |
| Maintenance compliance (%) | 100 × preventive orders with `is_completed_on_time` / preventive orders, by `due_date` |

The Power BI measures below do the same in DAX.

## Power BI project

The report is a Power BI Project (PBIP) in `analytics/powerbi/`: `OOAD.pbip`, the report in
`OOAD.Report/` and the model in `OOAD.SemanticModel/` (TMDL text files). The imported data
(`.pbi/cache.abf`) and local settings stay on your machine (`.gitignore`); the data source is
`127.0.0.1:5433`, database `ooad`, as `ooad_readonly` in Import mode.

To open it, with the database running:

1. Open `analytics\powerbi\OOAD.pbip` in Power BI Desktop (Windows, free).
2. **Home > Refresh**. The first time on a machine it asks for credentials: tab **Database**,
   user `ooad_readonly`, the `POSTGRES_READONLY_PASSWORD` from `.env`, level `127.0.0.1:5433;ooad`.
   If your `POSTGRES_HOST_PORT` is not 5433, change the server in **Transform data > Data source
   settings**.

### Model

- 15 relationships, all many-to-one from a fact to a dimension, filtering one way. Dates join on
  `dim_date[date]`; for maintenance orders `opened_date` is active and `due_date` and
  `completed_date` are inactive, used by the measures through `USERELATIONSHIP`.
- `dim_date` is marked as the date table; automatic date tables are off.
- Relationship auto-detection is off, so a refresh does not add relationships.

### Measures

| Measure | Table | DAX in short | Format |
| --- | --- | --- | --- |
| Fleet utilization % | `fact_vessel_day` | sum of mission hours / sum of available hours | 0.0% |
| Total operating cost (USD) | `fact_cost` | sum of `amount_usd` where `amount_type = "actual"` | $ |
| Actual cost of vessels (USD) | `fact_cost` | the same, only rows with a vessel | $ |
| Budget (USD) | `fact_cost` | sum of `amount_usd` where `amount_type = "budget"` | $ |
| Budget variance % | `fact_cost` | (actual of vessels - budget) / budget | 0.00% |
| Fuel consumption (m3) | `fact_fuel` | sum of `fuel_consumed_m3` | 0.000 |
| CO2 estimated (t) | `fact_fuel` | sum of `co2_estimated_t` | 0.0 |
| Failures | `fact_maintenance_order` | corrective orders, by `opened_date` | 0 |
| Run hours | `fact_equipment_run` | sum of `run_hours` where `previous_date` is on or after the first day of the period | 0.0 |
| MTBF (h) | `fact_maintenance_order` | run hours / failures | 0.0 |
| MTTR (h) | `fact_maintenance_order` | average `downtime_hours` of completed corrective orders, by `completed_date` | 0.0 |
| Maintenance compliance % | `fact_maintenance_order` | preventive orders completed on time / preventive orders, by `due_date` | 0.0% |
| Operating hours at sea (h) | `fact_fuel` | sum of `operating_hours` where `is_at_sea` | 0.0 |
| Fuel per hour at sea (m3/h) | `fact_fuel` | fuel at sea / operating hours at sea | 0.0000 |
| Fuel cost (USD) | `fact_fuel` | sum of `fuel_cost_usd` | $ |
| Missions completed | `fact_mission` | completed missions, by `actual_end_date` | 0 |
| Missions on time % | `fact_mission` | completed missions with `is_on_time` / missions completed | 0.0% |
| Average mission delay (h) | `fact_mission` | average `delay_hours` of completed missions | 0.0 |
| Mission cost variance % | `fact_mission` | (actual - estimated cost) / estimated, completed missions | 0.00% |
| Hours worked | `fact_hse_hours` | sum of `worked_hours`, by `month` | 0 |
| HSE events, Recordable injuries, Lost-time injuries, Near misses | `fact_hse_event` | counts, by `date` (`is_recordable`, `is_lost_time`, `is_near_miss`) | 0 |
| Days lost | `fact_hse_event` | sum of `lost_days` | 0 |
| Recordable injury rate, Lost-time injury rate, Near-miss rate | `fact_hse_event` | count x 200,000 / Hours worked | 0.00 |

The full DAX and a description of each measure are in
`OOAD.SemanticModel/definition/tables/<table>.tmdl`.

### Report pages

Five pages on the same 1920 x 1080 grid: title, a period slicer (December 2025 to November 2026
by default) and a vessel slicer, a row of cards, two charts and a table by vessel. Each page has
its own slicers.

| Page | Cards | Charts | Table by vessel |
| --- | --- | --- | --- |
| Executive | the 8 KPIs | fleet utilization by month; cost of vessels against budget by month | utilization, cost, fuel, MTBF |
| Fuel & CO2 | fuel, CO2, operating hours at sea, fuel per hour at sea, fuel cost | fuel by month; fuel by operating mode | the same five |
| Maintenance & reliability | MTBF, MTTR, compliance, failures | failures by month; MTBF by equipment type | failures, MTBF, MTTR, compliance |
| Cost vs budget | total cost, actual cost of vessels, budget, variance | cost of vessels against budget by month; cost by category | the same four |
| Missions & HSE (phase 7) | missions completed, on time %, average delay, cost variance, recordable injury rate, lost-time injury rate, near-miss rate, days lost | missions on time by month; near misses and recordable injuries by month | missions, on time %, hours worked, HSE events, recordable injuries and rate, near-miss rate |

### Check the measures against the API

In Power BI Desktop, **DAX query view**, run this query (change the dates, and remove or change
the vessel line, for the other scenarios):

```dax
EVALUATE
CALCULATETABLE (
    ROW (
        "Fleet utilization %", [Fleet utilization %],
        "Total operating cost (USD)", [Total operating cost (USD)],
        "Budget variance %", [Budget variance %],
        "Fuel consumption (m3)", [Fuel consumption (m3)],
        "CO2 estimated (t)", [CO2 estimated (t)],
        "MTBF (h)", [MTBF (h)],
        "MTTR (h)", [MTTR (h)],
        "Maintenance compliance %", [Maintenance compliance %]
    ),
    DATESBETWEEN ( dim_date[date], DATE ( 2025, 12, 1 ), DATE ( 2026, 11, 30 ) ),
    dim_vessel[vessel_code] = "SIM-PSV-02"
)
```

Expected with the seed-42 data, rounded as the API rounds them (the reference queries in
`analytics/sql/kpi/`):

| Scenario | Utilization | Cost (USD) | Variance | Fuel (m3) | CO2 (t) | MTBF (h) | MTTR (h) | Compliance |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Dec 2025 to Nov 2026, fleet | 54.5% | 168,742,730.14 | -0.34% | 61,253.008 | 166,920.6 | 9,410.1 | 42.2 | 85.5% |
| March 2026, fleet | 55.5% | 14,465,627.04 | 2.28% | 5,302.269 | 14,449.2 | 7,000.3 | 42.3 | 81.5% |
| Dec 2025 to Nov 2026, SIM-PSV-02 | 47.3% | 6,204,213.72 | -0.68% | 2,061.843 | 5,618.7 | 5,205.9 | 54.2 | 91.7% |

The query returns unrounded numbers: they must round to these values.

### Check the Missions & HSE measures

Same way, with this query:

```dax
EVALUATE
CALCULATETABLE (
    ROW (
        "Missions completed", [Missions completed],
        "Missions on time %", [Missions on time %],
        "Average mission delay (h)", [Average mission delay (h)],
        "Mission cost variance %", [Mission cost variance %],
        "Hours worked", [Hours worked],
        "Recordable injury rate", [Recordable injury rate],
        "Lost-time injury rate", [Lost-time injury rate],
        "Near-miss rate", [Near-miss rate]
    ),
    DATESBETWEEN ( dim_date[date], DATE ( 2025, 12, 1 ), DATE ( 2026, 11, 30 ) )
)
```

Expected with the seed-42 data (`mission_performance.sql` and `hse_rates.sql`):

| Scenario | Completed | On time | Delay (h) | Cost variance | Hours worked | Recordable rate | Lost-time rate | Near-miss rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Dec 2025 to Nov 2026, fleet | 427 | 23.0% | 7.6 | 4.48% | 2,223,600 | 2.16 | 0.90 | 16.46 |
| March 2026, fleet | 36 | 27.8% | 7.3 | 3.26% | 190,416 | 0.00 | 0.00 | 16.81 |
| Dec 2025 to Nov 2026, SIM-PSV-02 | 18 | 27.8% | 6.9 | 3.44% | 84,648 | 2.36 | 0.00 | 35.44 |

## Read-only role for Power BI

Once, after the migrations, and again whenever you change the password. From the repository root:

1. In `.env`, set `POSTGRES_READONLY_PASSWORD` to a new random value (16+ characters):

   ```powershell
   uv run --no-project python -c "import secrets; print(secrets.token_urlsafe(32))"
   ```

2. Let the role sign in:

   ```powershell
   docker compose run --rm migrate python -m app.cli set-readonly-db-password
   ```

   Expected: `Database role ooad_readonly can now sign in with POSTGRES_READONLY_PASSWORD.`

3. Check it reads the views and nothing else. Inside the database container the connection
   is trusted, so no password is asked; Power BI checks the password when it refreshes.

   ```powershell
   docker compose exec db psql -U ooad_readonly -d ooad -c "SELECT count(*) FROM analytics.fact_fuel;"
   docker compose exec db psql -U ooad_readonly -d ooad -c "SELECT count(*) FROM users;"
   ```

   Expected: `9410` for the first (seed 42); `permission denied for table users` for the second.
   If your `POSTGRES_DB` in `.env` is not `ooad`, use its value after `-d`.

## Limitations

- The views assume what the ETL guarantees: hour meters never go back (MTBF), missions of one
  vessel do not overlap (utilization), and periods start and end on whole UTC days.
- Without a period filter, `dim_date` and `fact_vessel_day` include whole years, future days
  too, which lowers utilization; the report always sets a period.
- Power BI Desktop runs only on Windows; the report is checked on the owner's machine, not in CI.
