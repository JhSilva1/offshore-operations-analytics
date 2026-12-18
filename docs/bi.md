# Business intelligence: star schema and Power BI

Last reviewed: 2026-12-17 · Covers: phase 5, step 5.1 (star schema views and read-only role)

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

The DAX measures that do the same in Power BI come in step 5.3.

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
   is trusted, so no password is asked; Power BI checks the password in step 5.3.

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
