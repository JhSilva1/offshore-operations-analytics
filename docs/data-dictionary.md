# Data dictionary

> Generated from the ORM models by `uv run python -m app.db.data_dictionary`.
> Do not edit by hand: change the models, add a migration, regenerate this file.

All data is simulated. Codes of vessels and equipment start with `SIM-`.
Timestamps are `TIMESTAMP WITH TIME ZONE` in UTC; money is `NUMERIC(14, 2)` in USD;
the unit of every measure is part of the column name.

Tables: 23.

## Relationships

```mermaid
erDiagram
    users |o--o{ alerts : acknowledged_by_user_id
    equipment |o--o{ alerts : equipment_id
    users |o--o{ alerts : resolved_by_user_id
    vessels |o--o{ alerts : vessel_id
    users |o--o{ audit_logs : user_id
    cost_categories ||--o{ cost_budgets : cost_category_id
    vessels ||--o{ cost_budgets : vessel_id
    equipment_types ||--o{ equipment : equipment_type_id
    vessels ||--o{ equipment : vessel_id
    equipment ||--o{ equipment_anomalies : equipment_id
    equipment_readings ||--o{ equipment_anomalies : reading_id
    equipment ||--o{ equipment_readings : equipment_id
    missions |o--o{ fuel_records : mission_id
    vessels ||--o{ fuel_records : vessel_id
    equipment |o--o{ hse_events : equipment_id
    missions |o--o{ hse_events : mission_id
    vessels ||--o{ hse_events : vessel_id
    vessels ||--o{ hse_worked_hours : vessel_id
    users |o--o{ maintenance_orders : created_by_user_id
    equipment ||--o{ maintenance_orders : equipment_id
    maintenance_types ||--o{ maintenance_orders : maintenance_type_id
    mission_types ||--o{ missions : mission_type_id
    vessels ||--o{ missions : vessel_id
    cost_categories ||--o{ operational_costs : cost_category_id
    fuel_records |o--o{ operational_costs : fuel_record_id
    maintenance_orders |o--o{ operational_costs : maintenance_order_id
    vessels |o--o{ operational_costs : vessel_id
    permissions ||--o{ role_permissions : permission_id
    roles ||--o{ role_permissions : role_id
    roles ||--o{ users : role_id
    vessel_types ||--o{ vessels : vessel_type_id
```

## alerts

An alert raised by a rule, from triggering to acknowledgement and resolution.

| Column | Type | Null | Default | Key |
| --- | --- | --- | --- | --- |
| id | BIGINT | no | identity (always) | PK |
| rule_code | VARCHAR(50) | no |  |  |
| dedup_key | VARCHAR(120) | no |  |  |
| severity | VARCHAR(10) | no |  |  |
| vessel_id | BIGINT | yes |  | FK → vessels.id (RESTRICT) |
| equipment_id | BIGINT | yes |  | FK → equipment.id (RESTRICT) |
| title | VARCHAR(200) | no |  |  |
| message | TEXT | no |  |  |
| triggered_at | TIMESTAMP WITH TIME ZONE | no |  |  |
| acknowledged_at | TIMESTAMP WITH TIME ZONE | yes |  |  |
| acknowledged_by_user_id | BIGINT | yes |  | FK → users.id (SET NULL) |
| resolved_at | TIMESTAMP WITH TIME ZONE | yes |  |  |
| resolved_by_user_id | BIGINT | yes |  | FK → users.id (SET NULL) |
| context | JSONB | no | `'{}'::jsonb` |  |
| created_at | TIMESTAMP WITH TIME ZONE | no | `now()` |  |

**Constraints and indexes**

- CHECK `ck_alerts_resolved_after_triggered`: `resolved_at IS NULL OR resolved_at >= triggered_at`
- CHECK `ck_alerts_rule_code_valid`: `rule_code IN ('EQUIPMENT_ANOMALY', 'MAINTENANCE_OVERDUE', 'BUDGET_OVERRUN', 'EQUIPMENT_FAILED')`
- CHECK `ck_alerts_severity_valid`: `severity IN ('info', 'warning', 'critical')`
- UNIQUE (rule_code, dedup_key)
- INDEX `ix_alerts_equipment_id` (alerts.equipment_id)
- INDEX `ix_alerts_open_severity` (alerts.severity) WHERE resolved_at IS NULL
- INDEX `ix_alerts_triggered_at` (alerts.triggered_at)
- INDEX `ix_alerts_vessel_id` (alerts.vessel_id)

## audit_logs

Who did what and when. Append-only: a trigger rejects UPDATE, DELETE and TRUNCATE.

| Column | Type | Null | Default | Key |
| --- | --- | --- | --- | --- |
| id | BIGINT | no | identity (always) | PK |
| occurred_at | TIMESTAMP WITH TIME ZONE | no | `now()` |  |
| user_id | BIGINT | yes |  | FK → users.id (SET NULL) |
| action | VARCHAR(20) | no |  |  |
| entity_type | VARCHAR(50) | yes |  |  |
| entity_id | BIGINT | yes |  |  |
| ip_address | INET | yes |  |  |
| user_agent | VARCHAR(255) | yes |  |  |
| changes | JSONB | yes |  |  |

**Constraints and indexes**

- CHECK `ck_audit_logs_action_valid`: `action IN ('LOGIN', 'LOGIN_FAILED', 'LOGOUT', 'CREATE', 'UPDATE', 'DELETE', 'EXPORT', 'AI_QUERY')`
- INDEX `ix_audit_logs_occurred_at` (audit_logs.occurred_at)
- INDEX `ix_audit_logs_user_id_occurred_at` (audit_logs.user_id, audit_logs.occurred_at)

## cost_budgets

Monthly budget per vessel and cost category. Base of the Budget Variance KPI.

| Column | Type | Null | Default | Key |
| --- | --- | --- | --- | --- |
| id | BIGINT | no | identity (always) | PK |
| vessel_id | BIGINT | no |  | FK → vessels.id (RESTRICT) |
| cost_category_id | BIGINT | no |  | FK → cost_categories.id (RESTRICT) |
| budget_month | DATE | no |  |  |
| amount | NUMERIC(14, 2) | no |  |  |
| currency | CHAR(3) | no | `USD` |  |
| updated_at | TIMESTAMP WITH TIME ZONE | no | `now()` |  |
| created_at | TIMESTAMP WITH TIME ZONE | no | `now()` |  |

**Constraints and indexes**

- CHECK `ck_cost_budgets_amount_not_negative`: `amount >= 0`
- CHECK `ck_cost_budgets_currency_usd`: `currency = 'USD'`
- CHECK `ck_cost_budgets_month_starts_on_day_1`: `EXTRACT(DAY FROM budget_month) = 1`
- UNIQUE (vessel_id, cost_category_id, budget_month)

## cost_categories

Fuel, maintenance, crew, logistics, equipment, services, operations.

| Column | Type | Null | Default | Key |
| --- | --- | --- | --- | --- |
| id | BIGINT | no | identity (always) | PK |
| code | VARCHAR(20) | no |  |  |
| name | VARCHAR(100) | no |  |  |

**Constraints and indexes**

- UNIQUE (code)

## equipment

A piece of equipment installed on one vessel (engine, generator, pump, ...).

| Column | Type | Null | Default | Key |
| --- | --- | --- | --- | --- |
| id | BIGINT | no | identity (always) | PK |
| code | VARCHAR(30) | no |  |  |
| vessel_id | BIGINT | no |  | FK → vessels.id (RESTRICT) |
| equipment_type_id | BIGINT | no |  | FK → equipment_types.id (RESTRICT) |
| name | VARCHAR(100) | no |  |  |
| manufacturer | VARCHAR(100) | no |  |  |
| installed_on | DATE | no |  |  |
| operating_hours | NUMERIC(10, 1) | no | `0` |  |
| criticality | VARCHAR(10) | no |  |  |
| status | VARCHAR(20) | no | `operational` |  |
| last_maintenance_at | TIMESTAMP WITH TIME ZONE | yes |  |  |
| next_maintenance_due_at | TIMESTAMP WITH TIME ZONE | yes |  |  |
| updated_at | TIMESTAMP WITH TIME ZONE | no | `now()` |  |
| created_at | TIMESTAMP WITH TIME ZONE | no | `now()` |  |

**Constraints and indexes**

- CHECK `ck_equipment_code_is_simulated`: `code LIKE 'SIM-%'`
- CHECK `ck_equipment_criticality_valid`: `criticality IN ('low', 'medium', 'high', 'critical')`
- CHECK `ck_equipment_operating_hours_not_negative`: `operating_hours >= 0`
- CHECK `ck_equipment_status_valid`: `status IN ('operational', 'degraded', 'failed', 'under_maintenance', 'decommissioned')`
- UNIQUE (code)
- INDEX `ix_equipment_equipment_type_id` (equipment.equipment_type_id)
- INDEX `ix_equipment_vessel_id_status` (equipment.vessel_id, equipment.status)

## equipment_anomalies

A reading flagged by the statistical anomaly detection (pipelines, step 6.1).

| Column | Type | Null | Default | Key |
| --- | --- | --- | --- | --- |
| id | BIGINT | no | identity (always) | PK |
| reading_id | BIGINT | no |  | FK → equipment_readings.id (CASCADE) |
| equipment_id | BIGINT | no |  | FK → equipment.id (RESTRICT) |
| recorded_at | TIMESTAMP WITH TIME ZONE | no |  |  |
| kind | VARCHAR(10) | no |  |  |
| sensor | VARCHAR(20) | no |  |  |
| value | NUMERIC(8, 2) | no |  |  |
| baseline | NUMERIC(8, 2) | no |  |  |
| score | NUMERIC(7, 2) | no |  |  |
| detector_version | VARCHAR(20) | no |  |  |
| created_at | TIMESTAMP WITH TIME ZONE | no | `now()` |  |

**Constraints and indexes**

- CHECK `ck_equipment_anomalies_kind_valid`: `kind IN ('spike', 'drift')`
- CHECK `ck_equipment_anomalies_sensor_valid`: `sensor IN ('temperature', 'pressure', 'vibration')`
- UNIQUE (reading_id)
- INDEX `ix_equipment_anomalies_equipment_id_recorded_at` (equipment_anomalies.equipment_id, equipment_anomalies.recorded_at)

## equipment_readings

One simulated sensor snapshot. Rows are history: never updated, never deleted.

| Column | Type | Null | Default | Key |
| --- | --- | --- | --- | --- |
| id | BIGINT | no | identity (always) | PK |
| equipment_id | BIGINT | no |  | FK → equipment.id (RESTRICT) |
| recorded_at | TIMESTAMP WITH TIME ZONE | no |  |  |
| temperature_c | NUMERIC(6, 2) | no |  |  |
| pressure_bar | NUMERIC(7, 2) | no |  |  |
| vibration_mm_s | NUMERIC(6, 2) | no |  |  |
| operating_hours | NUMERIC(10, 1) | no |  |  |
| injected_anomaly | BOOLEAN | no | `false` |  |
| created_at | TIMESTAMP WITH TIME ZONE | no | `now()` |  |

**Constraints and indexes**

- CHECK `ck_equipment_readings_operating_hours_not_negative`: `operating_hours >= 0`
- CHECK `ck_equipment_readings_vibration_not_negative`: `vibration_mm_s >= 0`
- UNIQUE (equipment_id, recorded_at)
- INDEX `ix_equipment_readings_recorded_at` (equipment_readings.recorded_at)

## equipment_types

Category of equipment with its SIMULATED normal operating ranges.

| Column | Type | Null | Default | Key |
| --- | --- | --- | --- | --- |
| id | BIGINT | no | identity (always) | PK |
| code | VARCHAR(20) | no |  |  |
| name | VARCHAR(100) | no |  |  |
| temperature_min_c | NUMERIC(6, 2) | no |  |  |
| temperature_max_c | NUMERIC(6, 2) | no |  |  |
| pressure_min_bar | NUMERIC(7, 2) | no |  |  |
| pressure_max_bar | NUMERIC(7, 2) | no |  |  |
| vibration_max_mm_s | NUMERIC(6, 2) | no |  |  |
| maintenance_interval_hours | INTEGER | no |  |  |

**Constraints and indexes**

- CHECK `ck_equipment_types_interval_positive`: `maintenance_interval_hours > 0`
- CHECK `ck_equipment_types_pressure_range_valid`: `pressure_min_bar < pressure_max_bar`
- CHECK `ck_equipment_types_temperature_range_valid`: `temperature_min_c < temperature_max_c`
- CHECK `ck_equipment_types_vibration_max_positive`: `vibration_max_mm_s > 0`
- UNIQUE (code)

## etl_runs

One execution of the data pipeline, with its row counts and quality report.

| Column | Type | Null | Default | Key |
| --- | --- | --- | --- | --- |
| id | BIGINT | no | identity (always) | PK |
| started_at | TIMESTAMP WITH TIME ZONE | no | `now()` |  |
| finished_at | TIMESTAMP WITH TIME ZONE | yes |  |  |
| status | VARCHAR(20) | no | `running` |  |
| seed | INTEGER | yes |  |  |
| source | VARCHAR(255) | no |  |  |
| rows_read | INTEGER | no | `0` |  |
| rows_loaded | INTEGER | no | `0` |  |
| rows_rejected | INTEGER | no | `0` |  |
| report_path | VARCHAR(255) | yes |  |  |
| error_message | TEXT | yes |  |  |

**Constraints and indexes**

- CHECK `ck_etl_runs_finished_after_started`: `finished_at IS NULL OR finished_at >= started_at`
- CHECK `ck_etl_runs_row_counts_not_negative`: `rows_read >= 0 AND rows_loaded >= 0 AND rows_rejected >= 0`
- CHECK `ck_etl_runs_status_valid`: `status IN ('running', 'succeeded', 'failed')`
- INDEX `ix_etl_runs_started_at` (etl_runs.started_at)

## fuel_records

Grain: one vessel, one day, one operating mode.

| Column | Type | Null | Default | Key |
| --- | --- | --- | --- | --- |
| id | BIGINT | no | identity (always) | PK |
| vessel_id | BIGINT | no |  | FK → vessels.id (RESTRICT) |
| mission_id | BIGINT | yes |  | FK → missions.id (SET NULL) |
| record_date | DATE | no |  |  |
| operating_mode | VARCHAR(20) | no |  |  |
| operating_hours | NUMERIC(5, 2) | no |  |  |
| fuel_type | VARCHAR(10) | no | `MGO` |  |
| fuel_consumed_m3 | NUMERIC(10, 3) | no |  |  |
| fuel_price_usd_per_m3 | NUMERIC(10, 2) | no |  |  |
| fuel_cost_usd | NUMERIC(14, 2) | no | computed: `round(fuel_consumed_m3 * fuel_price_usd_per_m3, 2)` |  |
| distance_nm | NUMERIC(8, 1) | yes |  |  |
| created_at | TIMESTAMP WITH TIME ZONE | no | `now()` |  |

**Constraints and indexes**

- CHECK `ck_fuel_records_consumption_not_negative`: `fuel_consumed_m3 >= 0`
- CHECK `ck_fuel_records_distance_not_negative`: `distance_nm IS NULL OR distance_nm >= 0`
- CHECK `ck_fuel_records_fuel_type_valid`: `fuel_type IN ('MGO')`
- CHECK `ck_fuel_records_hours_in_day`: `operating_hours > 0 AND operating_hours <= 24`
- CHECK `ck_fuel_records_operating_mode_valid`: `operating_mode IN ('transit', 'dp_operation', 'standby', 'port')`
- CHECK `ck_fuel_records_price_positive`: `fuel_price_usd_per_m3 > 0`
- UNIQUE (vessel_id, record_date, operating_mode)
- INDEX `ix_fuel_records_mission_id` (fuel_records.mission_id)
- INDEX `ix_fuel_records_record_date` (fuel_records.record_date)

## hse_events

One reported event on board a vessel.

| Column | Type | Null | Default | Key |
| --- | --- | --- | --- | --- |
| id | BIGINT | no | identity (always) | PK |
| code | VARCHAR(20) | no |  |  |
| vessel_id | BIGINT | no |  | FK → vessels.id (RESTRICT) |
| mission_id | BIGINT | yes |  | FK → missions.id (SET NULL) |
| equipment_id | BIGINT | yes |  | FK → equipment.id (SET NULL) |
| occurred_at | TIMESTAMP WITH TIME ZONE | no |  |  |
| event_type | VARCHAR(30) | no |  |  |
| severity | VARCHAR(10) | no |  |  |
| title | VARCHAR(200) | no |  |  |
| description | TEXT | yes |  |  |
| lost_days | SMALLINT | yes |  |  |
| status | VARCHAR(10) | no |  |  |
| closed_at | TIMESTAMP WITH TIME ZONE | yes |  |  |
| updated_at | TIMESTAMP WITH TIME ZONE | no | `now()` |  |
| created_at | TIMESTAMP WITH TIME ZONE | no | `now()` |  |

**Constraints and indexes**

- CHECK `ck_hse_events_closed_after`: `closed_at IS NULL OR closed_at >= occurred_at`
- CHECK `ck_hse_events_closed_has_closed_at`: `(status = 'closed') = (closed_at IS NOT NULL)`
- CHECK `ck_hse_events_event_type_valid`: `event_type IN ('observation', 'near_miss', 'first_aid', 'medical_treatment', 'lost_time_injury', 'property_damage', 'environmental')`
- CHECK `ck_hse_events_lost_days_only_for_lti`: `(event_type = 'lost_time_injury') = (lost_days IS NOT NULL AND lost_days > 0)`
- CHECK `ck_hse_events_severity_valid`: `severity IN ('low', 'medium', 'high')`
- CHECK `ck_hse_events_status_valid`: `status IN ('open', 'closed')`
- UNIQUE (code)
- INDEX `ix_hse_events_occurred_at` (hse_events.occurred_at)
- INDEX `ix_hse_events_vessel_id` (hse_events.vessel_id)

## hse_worked_hours

Hours worked on board, per vessel and month: the exposure that rates are divided by.

| Column | Type | Null | Default | Key |
| --- | --- | --- | --- | --- |
| id | BIGINT | no | identity (always) | PK |
| vessel_id | BIGINT | no |  | FK → vessels.id (RESTRICT) |
| month | DATE | no |  |  |
| person_days | INTEGER | no |  |  |
| worked_hours | NUMERIC(12, 1) | no |  |  |
| updated_at | TIMESTAMP WITH TIME ZONE | no | `now()` |  |
| created_at | TIMESTAMP WITH TIME ZONE | no | `now()` |  |

**Constraints and indexes**

- CHECK `ck_hse_worked_hours_month_first_day`: `EXTRACT(DAY FROM month) = 1`
- CHECK `ck_hse_worked_hours_person_days_not_negative`: `person_days >= 0`
- CHECK `ck_hse_worked_hours_worked_hours_not_negative`: `worked_hours >= 0`
- UNIQUE (vessel_id, month)
- INDEX `ix_hse_worked_hours_month` (hse_worked_hours.month)

## maintenance_orders

A unit of maintenance work on one piece of equipment, from opening to completion.

| Column | Type | Null | Default | Key |
| --- | --- | --- | --- | --- |
| id | BIGINT | no | identity (always) | PK |
| code | VARCHAR(20) | no |  |  |
| equipment_id | BIGINT | no |  | FK → equipment.id (RESTRICT) |
| maintenance_type_id | BIGINT | no |  | FK → maintenance_types.id (RESTRICT) |
| priority | VARCHAR(10) | no |  |  |
| status | VARCHAR(20) | no | `open` |  |
| title | VARCHAR(200) | no |  |  |
| description | TEXT | yes |  |  |
| failure_mode | VARCHAR(100) | yes |  |  |
| opened_at | TIMESTAMP WITH TIME ZONE | no |  |  |
| due_date | DATE | yes |  |  |
| started_at | TIMESTAMP WITH TIME ZONE | yes |  |  |
| completed_at | TIMESTAMP WITH TIME ZONE | yes |  |  |
| downtime_hours | NUMERIC(8, 2) | yes |  |  |
| labor_cost | NUMERIC(14, 2) | no | `0` |  |
| parts_cost | NUMERIC(14, 2) | no | `0` |  |
| created_by_user_id | BIGINT | yes |  | FK → users.id (SET NULL) |
| updated_at | TIMESTAMP WITH TIME ZONE | no | `now()` |  |
| created_at | TIMESTAMP WITH TIME ZONE | no | `now()` |  |

**Constraints and indexes**

- CHECK `ck_maintenance_orders_complete_after_start`: `completed_at IS NULL OR (started_at IS NOT NULL AND completed_at >= started_at)`
- CHECK `ck_maintenance_orders_completed_has_date`: `status <> 'completed' OR completed_at IS NOT NULL`
- CHECK `ck_maintenance_orders_costs_not_negative`: `labor_cost >= 0 AND parts_cost >= 0`
- CHECK `ck_maintenance_orders_downtime_valid`: `downtime_hours IS NULL OR downtime_hours >= 0`
- CHECK `ck_maintenance_orders_priority_valid`: `priority IN ('low', 'medium', 'high', 'critical')`
- CHECK `ck_maintenance_orders_start_after_open`: `started_at IS NULL OR started_at >= opened_at`
- CHECK `ck_maintenance_orders_status_valid`: `status IN ('open', 'scheduled', 'in_progress', 'completed', 'cancelled')`
- UNIQUE (code)
- INDEX `ix_maintenance_orders_equipment_id_status` (maintenance_orders.equipment_id, maintenance_orders.status)
- INDEX `ix_maintenance_orders_maintenance_type_id` (maintenance_orders.maintenance_type_id)
- INDEX `ix_maintenance_orders_open_due_date` (maintenance_orders.due_date) WHERE status IN ('open', 'scheduled', 'in_progress')

## maintenance_types

Preventive, corrective, predictive or inspection.

| Column | Type | Null | Default | Key |
| --- | --- | --- | --- | --- |
| id | BIGINT | no | identity (always) | PK |
| code | VARCHAR(20) | no |  |  |
| name | VARCHAR(100) | no |  |  |
| is_planned | BOOLEAN | no |  |  |

**Constraints and indexes**

- UNIQUE (code)

## mission_types

Kind of job a vessel performs: supply run, anchor handling, ROV support, ...

| Column | Type | Null | Default | Key |
| --- | --- | --- | --- | --- |
| id | BIGINT | no | identity (always) | PK |
| code | VARCHAR(30) | no |  |  |
| name | VARCHAR(100) | no |  |  |

**Constraints and indexes**

- UNIQUE (code)

## missions

A job performed by one vessel, with planned and actual dates and costs.

| Column | Type | Null | Default | Key |
| --- | --- | --- | --- | --- |
| id | BIGINT | no | identity (always) | PK |
| code | VARCHAR(20) | no |  |  |
| vessel_id | BIGINT | no |  | FK → vessels.id (RESTRICT) |
| mission_type_id | BIGINT | no |  | FK → mission_types.id (RESTRICT) |
| status | VARCHAR(20) | no | `planned` |  |
| planned_start | TIMESTAMP WITH TIME ZONE | no |  |  |
| planned_end | TIMESTAMP WITH TIME ZONE | no |  |  |
| actual_start | TIMESTAMP WITH TIME ZONE | yes |  |  |
| actual_end | TIMESTAMP WITH TIME ZONE | yes |  |  |
| estimated_cost_usd | NUMERIC(14, 2) | no |  |  |
| actual_cost_usd | NUMERIC(14, 2) | yes |  |  |
| origin | VARCHAR(100) | no |  |  |
| destination | VARCHAR(100) | no |  |  |
| updated_at | TIMESTAMP WITH TIME ZONE | no | `now()` |  |
| created_at | TIMESTAMP WITH TIME ZONE | no | `now()` |  |

**Constraints and indexes**

- CHECK `ck_missions_actual_range_valid`: `actual_end IS NULL OR (actual_start IS NOT NULL AND actual_end > actual_start)`
- CHECK `ck_missions_completed_has_dates`: `status <> 'completed' OR (actual_start IS NOT NULL AND actual_end IS NOT NULL)`
- CHECK `ck_missions_costs_not_negative`: `estimated_cost_usd >= 0 AND (actual_cost_usd IS NULL OR actual_cost_usd >= 0)`
- CHECK `ck_missions_planned_range_valid`: `planned_end > planned_start`
- CHECK `ck_missions_status_valid`: `status IN ('planned', 'in_progress', 'completed', 'cancelled')`
- EXCLUDE `ex_missions_vessel_no_overlap`: no two rows with the same vessel and overlapping time range (cancelled rows ignored)
- UNIQUE (code)
- INDEX `ix_missions_mission_type_id` (missions.mission_type_id)
- INDEX `ix_missions_vessel_id` (missions.vessel_id)

## operational_costs

Single ledger of operating costs; every cost total in the system is summed from here.

| Column | Type | Null | Default | Key |
| --- | --- | --- | --- | --- |
| id | BIGINT | no | identity (always) | PK |
| vessel_id | BIGINT | yes |  | FK → vessels.id (RESTRICT) |
| cost_category_id | BIGINT | no |  | FK → cost_categories.id (RESTRICT) |
| cost_center | VARCHAR(20) | no |  |  |
| incurred_on | DATE | no |  |  |
| amount | NUMERIC(14, 2) | no |  |  |
| currency | CHAR(3) | no | `USD` |  |
| description | VARCHAR(255) | yes |  |  |
| maintenance_order_id | BIGINT | yes |  | FK → maintenance_orders.id (RESTRICT) |
| fuel_record_id | BIGINT | yes |  | FK → fuel_records.id (RESTRICT) |
| source | VARCHAR(20) | no | `manual` |  |
| created_at | TIMESTAMP WITH TIME ZONE | no | `now()` |  |

**Constraints and indexes**

- CHECK `ck_operational_costs_amount_not_negative`: `amount >= 0`
- CHECK `ck_operational_costs_currency_usd`: `currency = 'USD'`
- CHECK `ck_operational_costs_single_origin`: `maintenance_order_id IS NULL OR fuel_record_id IS NULL`
- CHECK `ck_operational_costs_source_valid`: `source IN ('generated', 'manual')`
- UNIQUE (fuel_record_id)
- INDEX `ix_operational_costs_cost_category_id_incurred_on` (operational_costs.cost_category_id, operational_costs.incurred_on)
- INDEX `ix_operational_costs_incurred_on` (operational_costs.incurred_on)
- INDEX `ix_operational_costs_maintenance_order_id` (operational_costs.maintenance_order_id)
- INDEX `ix_operational_costs_vessel_id_incurred_on` (operational_costs.vessel_id, operational_costs.incurred_on)

## permissions

An atomic right in the form resource:action, e.g. vessels:write.

| Column | Type | Null | Default | Key |
| --- | --- | --- | --- | --- |
| id | BIGINT | no | identity (always) | PK |
| code | VARCHAR(50) | no |  |  |
| description | TEXT | yes |  |  |

**Constraints and indexes**

- CHECK `ck_permissions_code_format`: `code ~ '^[a-z_]+:[a-z_]+$'`
- UNIQUE (code)

## role_permissions

Links each role to its permissions (many-to-many).

| Column | Type | Null | Default | Key |
| --- | --- | --- | --- | --- |
| role_id | BIGINT | no |  | PK, FK → roles.id (CASCADE) |
| permission_id | BIGINT | no |  | PK, FK → permissions.id (CASCADE) |

## roles

One of the five profiles: Administrator, Operations Manager, ... Viewer.

| Column | Type | Null | Default | Key |
| --- | --- | --- | --- | --- |
| id | BIGINT | no | identity (always) | PK |
| name | VARCHAR(50) | no |  |  |
| description | TEXT | yes |  |  |

**Constraints and indexes**

- UNIQUE (name)

## users

A person who signs in. Exactly one role per user; passwords are stored only as hashes.

| Column | Type | Null | Default | Key |
| --- | --- | --- | --- | --- |
| id | BIGINT | no | identity (always) | PK |
| email | VARCHAR(255) | no |  |  |
| full_name | VARCHAR(150) | no |  |  |
| password_hash | VARCHAR(255) | no |  |  |
| role_id | BIGINT | no |  | FK → roles.id (RESTRICT) |
| is_active | BOOLEAN | no | `true` |  |
| failed_login_count | SMALLINT | no | `0` |  |
| locked_until | TIMESTAMP WITH TIME ZONE | yes |  |  |
| last_login_at | TIMESTAMP WITH TIME ZONE | yes |  |  |
| updated_at | TIMESTAMP WITH TIME ZONE | no | `now()` |  |
| created_at | TIMESTAMP WITH TIME ZONE | no | `now()` |  |

**Constraints and indexes**

- CHECK `ck_users_failed_login_count_not_negative`: `failed_login_count >= 0`
- INDEX `ix_users_role_id` (users.role_id)
- UNIQUE INDEX `uq_users_email_lower` (lower(users.email))

## vessel_types

PSV, AHTS, RSV, OSRV, CREW. See docs/data-dictionary.md for what each one does.

| Column | Type | Null | Default | Key |
| --- | --- | --- | --- | --- |
| id | BIGINT | no | identity (always) | PK |
| code | VARCHAR(10) | no |  |  |
| name | VARCHAR(100) | no |  |  |
| description | TEXT | yes |  |  |

**Constraints and indexes**

- UNIQUE (code)

## vessels

A fictitious offshore support vessel and its current operational status.

| Column | Type | Null | Default | Key |
| --- | --- | --- | --- | --- |
| id | BIGINT | no | identity (always) | PK |
| code | VARCHAR(20) | no |  |  |
| name | VARCHAR(100) | no |  |  |
| vessel_type_id | BIGINT | no |  | FK → vessel_types.id (RESTRICT) |
| status | VARCHAR(20) | no | `standby` |  |
| deadweight_t | NUMERIC(10, 2) | no |  |  |
| deck_area_m2 | NUMERIC(8, 2) | yes |  |  |
| fuel_capacity_m3 | NUMERIC(8, 2) | no |  |  |
| crew_capacity | SMALLINT | no |  |  |
| build_year | SMALLINT | no |  |  |
| home_port | VARCHAR(100) | no |  |  |
| is_active | BOOLEAN | no | `true` |  |
| updated_at | TIMESTAMP WITH TIME ZONE | no | `now()` |  |
| created_at | TIMESTAMP WITH TIME ZONE | no | `now()` |  |

**Constraints and indexes**

- CHECK `ck_vessels_build_year_range`: `build_year BETWEEN 1980 AND 2030`
- CHECK `ck_vessels_code_is_simulated`: `code LIKE 'SIM-%'`
- CHECK `ck_vessels_crew_capacity_positive`: `crew_capacity > 0`
- CHECK `ck_vessels_deadweight_positive`: `deadweight_t > 0`
- CHECK `ck_vessels_deck_area_positive`: `deck_area_m2 IS NULL OR deck_area_m2 > 0`
- CHECK `ck_vessels_fuel_capacity_positive`: `fuel_capacity_m3 > 0`
- CHECK `ck_vessels_status_valid`: `status IN ('operating', 'standby', 'maintenance', 'dry_dock', 'inactive')`
- UNIQUE (code)
- UNIQUE (name)
- INDEX `ix_vessels_status` (vessels.status)
- INDEX `ix_vessels_vessel_type_id` (vessels.vessel_type_id)
