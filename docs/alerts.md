# Alerts

> All data in this project is simulated. The thresholds below are choices made for this
> portfolio project, not values from any standard, regulator or real company.

Alerts point people at something that needs a look: a sensor drifting, an order past its due
date, a vessel over budget, a machine out of service. They are raised by **four deterministic
rules**, run by a command after the ETL (decision D22). No model decides anything: each rule is
a SQL file in `analytics/sql/alerts/` and a few lines of Python that word the alert.

## Running it

From `pipelines/`, after the ETL and the anomaly detection:

```bash
uv run python -m ooad_pipelines.alerts            # evaluate now and store
uv run python -m ooad_pipelines.alerts --dry-run  # evaluate and roll back: nothing stored
uv run python -m ooad_pipelines.alerts --as-of 2026-12-01T00:00:00Z
```

It prints, per rule, what it found, raised, resolved and what is still open. Running it twice
raises nothing new.

## The rules

| Rule | Kind | Raised when | Severity | Resolved by the rule when |
| --- | --- | --- | --- | --- |
| `EQUIPMENT_ANOMALY` | event | an anomaly episode of one equipment (flags less than 48 h apart, [anomaly-detection.md](anomaly-detection.md)) whose last flag is within 90 days | critical: drift on equipment of critical criticality; warning: other drifts; info: spikes only | a reading of that equipment comes more than 48 h after the last flag. If the data of the equipment stops, the alert stays open: nothing shows the episode ended |
| `BUDGET_OVERRUN` | event | a vessel's cost in one of the last 3 closed months is more than 10% over its budget (vessel lines, as in [budget variance](kpi-catalog.md#budget-variance)) | critical above 25%, warning above 10% | never: a closed month does not change. A person resolves it |
| `MAINTENANCE_OVERDUE` | state | an order is open, scheduled or in progress after its due date ([overdue orders](kpi-catalog.md#overdue-orders)) | critical for critical priority, warning otherwise | the order is completed or cancelled, or its due date moves |
| `EQUIPMENT_FAILED` | state | equipment has status `failed` | critical | the status is no longer `failed` |

The thresholds live in `RuleSettings` in `pipelines/ooad_pipelines/alerts.py`.

## Lifecycle and keys

Each alert has `triggered_at`, then optionally `acknowledged_at` (someone has seen it) and
`resolved_at`. `resolved_by_user_id` is empty when the rule resolved it.

- **Keys**: every occurrence has a `dedup_key`, unique per rule (migration `0008`): the
  equipment and the start of the episode, the vessel and the month, the order code, the
  equipment code. A second run finds the same keys and raises nothing.
- **Event rules** describe something that happened; an anomaly episode that already ended is
  stored resolved at the moment it ended.
- **State rules** keep one open alert per order or equipment while the condition holds. If the
  condition comes back after it was resolved, a new alert is raised with the next key
  (`MO-2026-0042#2`), so the history is kept.
- An alert someone has **acknowledged or resolved is never changed** by the command. Nothing is
  ever deleted.
- `triggered_at` is when the condition started: the first flag, the day after the due date,
  the first day after the month. For failed equipment it is the run time, because the
  equipment table keeps no history of status changes.

The API role `ooad_api` can read and update alerts (to acknowledge and resolve them, step 7.4)
but cannot insert or delete them; only the command raises them.

## In the API and the portal

| Endpoint | Permission | What it does |
| --- | --- | --- |
| `GET /api/v1/alerts` | `alerts:read` | List; `state` = `unresolved` (default: open and acknowledged), `open`, `acknowledged`, `resolved` or `all`; filters by severity, rule, vessel and title text; most severe and latest first |
| `GET /api/v1/alerts/summary` | `alerts:read` | Alerts waiting (not acknowledged), acknowledged, and not resolved by severity: the count next to "Alerts" in the menu |
| `GET /api/v1/alerts/{id}` | `alerts:read` | One alert |
| `GET /api/v1/alerts/export.csv` | `alerts:read` and `reports:export` | The filtered list as CSV (same filters, same rule for budget amounts); the download is audited |
| `POST /api/v1/alerts/{id}/acknowledge` | `alerts:write` | Someone has seen it; 409 if already acknowledged or resolved |
| `POST /api/v1/alerts/{id}/resolve` | `alerts:write` | Close it, with an optional note (up to 500 characters); also acknowledges it; 409 if already resolved |

Acknowledging and resolving write an `UPDATE` row in the audit log with the state before and
after (and the note). There is no endpoint to create or delete an alert. Roles with
`alerts:write`: Administrator, Operations Manager, Maintenance Analyst. A budget alert shown to a
role without `costs:read` (Viewer) keeps the vessel and the month but not the amounts.

## On the simulated data

The export was taken on 2026-12-01, so a run today finds the data frozen at that moment. On
seed 42, run on 2026-12-28: 68 anomaly episodes (12 still open), 18 budget overruns, 16 overdue
orders and 1 failed machine, 103 alerts in all. The overdue count is the same as the
[overdue orders](kpi-catalog.md#overdue-orders) KPI; a test checks it.
