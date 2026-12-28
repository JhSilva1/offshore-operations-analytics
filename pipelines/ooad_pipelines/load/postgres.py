"""Loads the cleaned rows into PostgreSQL, idempotently, in one transaction.

How each table is loaded:
- Tables with a natural key (codes, or vessel + date + mode for fuel): rows are copied to a
  temporary staging table, then inserted with INSERT ... ON CONFLICT (key) DO UPDATE. A row
  whose values did not change is left alone, so a second run with the same files reports
  0 inserted and 0 updated.
- operational_costs has no natural key: the lines with source 'generated' are owned by the
  ETL, so they are deleted and inserted again in the same transaction. Lines with source
  'manual' are never touched.

Every table is written in one transaction: if anything fails, nothing is written. Each run
is recorded in etl_runs, in its own short transactions, so a failed run is recorded too.
Rows that are no longer in the files are not deleted (see docs/etl.md).
"""

from dataclasses import dataclass

import psycopg
from psycopg import sql

from ooad_pipelines.transform.clean import TableResult


@dataclass(frozen=True)
class TableLoad:
    target: str
    columns: tuple[tuple[str, str], ...]  # (target column, SQL expression over the staging row)
    joins: str
    conflict: tuple[str, ...] | None  # None: replace the generated rows
    has_updated_at: bool = True


def _cols(*pairs: tuple[str, str]) -> tuple[tuple[str, str], ...]:
    return pairs


LOADS: dict[str, TableLoad] = {
    "vessels": TableLoad(
        "vessels",
        _cols(
            ("code", "s.code"),
            ("name", "s.name"),
            ("vessel_type_id", "vt.id"),
            ("status", "s.status"),
            ("deadweight_t", "s.deadweight_t::numeric"),
            ("deck_area_m2", "s.deck_area_m2::numeric"),
            ("fuel_capacity_m3", "s.fuel_capacity_m3::numeric"),
            ("crew_capacity", "s.crew_capacity::smallint"),
            ("build_year", "s.build_year::smallint"),
            ("home_port", "s.home_port"),
            ("is_active", "s.is_active::boolean"),
        ),
        "LEFT JOIN vessel_types vt ON vt.code = s.vessel_type_code",
        ("code",),
    ),
    "equipment": TableLoad(
        "equipment",
        _cols(
            ("code", "s.code"),
            ("vessel_id", "v.id"),
            ("equipment_type_id", "et.id"),
            ("name", "s.name"),
            ("manufacturer", "s.manufacturer"),
            ("installed_on", "s.installed_on::date"),
            ("operating_hours", "s.operating_hours::numeric"),
            ("criticality", "s.criticality"),
            ("status", "s.status"),
            ("last_maintenance_at", "s.last_maintenance_at::timestamptz"),
            ("next_maintenance_due_at", "s.next_maintenance_due_at::timestamptz"),
        ),
        "LEFT JOIN vessels v ON v.code = s.vessel_code "
        "LEFT JOIN equipment_types et ON et.code = s.equipment_type_code",
        ("code",),
    ),
    "missions": TableLoad(
        "missions",
        _cols(
            ("code", "s.code"),
            ("vessel_id", "v.id"),
            ("mission_type_id", "mt.id"),
            ("status", "s.status"),
            ("planned_start", "s.planned_start::timestamptz"),
            ("planned_end", "s.planned_end::timestamptz"),
            ("actual_start", "s.actual_start::timestamptz"),
            ("actual_end", "s.actual_end::timestamptz"),
            ("estimated_cost_usd", "s.estimated_cost_usd::numeric"),
            ("actual_cost_usd", "s.actual_cost_usd::numeric"),
            ("origin", "s.origin"),
            ("destination", "s.destination"),
        ),
        "LEFT JOIN vessels v ON v.code = s.vessel_code "
        "LEFT JOIN mission_types mt ON mt.code = s.mission_type_code",
        ("code",),
    ),
    "fuel_records": TableLoad(
        "fuel_records",
        _cols(
            ("vessel_id", "v.id"),
            ("mission_id", "m.id"),
            ("record_date", "s.record_date::date"),
            ("operating_mode", "s.operating_mode"),
            ("operating_hours", "s.operating_hours::numeric"),
            ("fuel_type", "s.fuel_type"),
            ("fuel_consumed_m3", "s.fuel_consumed_m3::numeric"),
            ("fuel_price_usd_per_m3", "s.fuel_price_usd_per_m3::numeric"),
            ("distance_nm", "s.distance_nm::numeric"),
        ),
        "LEFT JOIN vessels v ON v.code = s.vessel_code "
        "LEFT JOIN missions m ON m.code = s.mission_code",
        ("vessel_id", "record_date", "operating_mode"),
        has_updated_at=False,
    ),
    "equipment_readings": TableLoad(
        "equipment_readings",
        _cols(
            ("equipment_id", "e.id"),
            ("recorded_at", "s.recorded_at::timestamptz"),
            ("temperature_c", "s.temperature_c::numeric"),
            ("pressure_bar", "s.pressure_bar::numeric"),
            ("vibration_mm_s", "s.vibration_mm_s::numeric"),
            ("operating_hours", "s.operating_hours::numeric"),
            ("injected_anomaly", "s.injected_anomaly::boolean"),
        ),
        "LEFT JOIN equipment e ON e.code = s.equipment_code",
        ("equipment_id", "recorded_at"),
        has_updated_at=False,
    ),
    "maintenance_orders": TableLoad(
        "maintenance_orders",
        _cols(
            ("code", "s.code"),
            ("equipment_id", "e.id"),
            ("maintenance_type_id", "mt.id"),
            ("priority", "s.priority"),
            ("status", "s.status"),
            ("title", "s.title"),
            ("description", "s.description"),
            ("failure_mode", "s.failure_mode"),
            ("opened_at", "s.opened_at::timestamptz"),
            ("due_date", "s.due_date::date"),
            ("started_at", "s.started_at::timestamptz"),
            ("completed_at", "s.completed_at::timestamptz"),
            ("downtime_hours", "s.downtime_hours::numeric"),
            ("labor_cost", "s.labor_cost::numeric"),
            ("parts_cost", "s.parts_cost::numeric"),
        ),
        "LEFT JOIN equipment e ON e.code = s.equipment_code "
        "LEFT JOIN maintenance_types mt ON mt.code = s.maintenance_type_code",
        ("code",),
    ),
    "operational_costs": TableLoad(
        "operational_costs",
        _cols(
            ("vessel_id", "v.id"),
            ("cost_category_id", "cc.id"),
            ("cost_center", "s.cost_center"),
            ("incurred_on", "s.incurred_on::date"),
            ("amount", "s.amount::numeric"),
            ("currency", "s.currency"),
            ("description", "s.description"),
            ("maintenance_order_id", "mo.id"),
            ("fuel_record_id", "f.id"),
            ("source", "s.source"),
        ),
        "LEFT JOIN vessels v ON v.code = s.vessel_code "
        "LEFT JOIN cost_categories cc ON cc.code = s.cost_category_code "
        "LEFT JOIN maintenance_orders mo ON mo.code = s.maintenance_order_code "
        "LEFT JOIN fuel_records f ON f.vessel_id = v.id "
        "AND f.record_date = s.fuel_record_date::date "
        "AND f.operating_mode = s.fuel_operating_mode",
        None,
        has_updated_at=False,
    ),
    "cost_budgets": TableLoad(
        "cost_budgets",
        _cols(
            ("vessel_id", "v.id"),
            ("cost_category_id", "cc.id"),
            ("budget_month", "s.budget_month::date"),
            ("amount", "s.amount::numeric"),
            ("currency", "s.currency"),
        ),
        "LEFT JOIN vessels v ON v.code = s.vessel_code "
        "LEFT JOIN cost_categories cc ON cc.code = s.cost_category_code",
        ("vessel_id", "cost_category_id", "budget_month"),
    ),
    "hse_worked_hours": TableLoad(
        "hse_worked_hours",
        _cols(
            ("vessel_id", "v.id"),
            ("month", "s.month::date"),
            ("person_days", "s.person_days::integer"),
            ("worked_hours", "s.worked_hours::numeric"),
        ),
        "LEFT JOIN vessels v ON v.code = s.vessel_code",
        ("vessel_id", "month"),
    ),
    "hse_events": TableLoad(
        "hse_events",
        _cols(
            ("code", "s.code"),
            ("vessel_id", "v.id"),
            ("mission_id", "m.id"),
            ("equipment_id", "e.id"),
            ("occurred_at", "s.occurred_at::timestamptz"),
            ("event_type", "s.event_type"),
            ("severity", "s.severity"),
            ("title", "s.title"),
            ("description", "s.description"),
            ("lost_days", "s.lost_days::smallint"),
            ("status", "s.status"),
            ("closed_at", "s.closed_at::timestamptz"),
        ),
        "LEFT JOIN vessels v ON v.code = s.vessel_code "
        "LEFT JOIN missions m ON m.code = s.mission_code "
        "LEFT JOIN equipment e ON e.code = s.equipment_code",
        ("code",),
    ),
}
# LEFT JOIN on purpose: a code that is not in the database gives NULL, and the NOT NULL
# constraint stops the load with an error, instead of an inner join dropping the row silently.


def _names(names: list[str] | tuple[str, ...], prefix: str | None = None) -> sql.Composed:
    return sql.SQL(", ").join(
        sql.Identifier(prefix, name) if prefix else sql.Identifier(name) for name in names
    )


def upsert_sql(load: TableLoad, stage: str) -> sql.Composed:
    """The INSERT for one table.

    Table and column names go in as identifiers (quoted by psycopg); the select expressions
    and joins are the fixed fragments written in LOADS above, never input data.
    """
    names = [name for name, _ in load.columns]
    select = sql.SQL(", ").join(sql.SQL(expression) for _, expression in load.columns)
    statement = sql.SQL(
        "INSERT INTO {target} AS t ({names}) SELECT {select} FROM {stage} s {joins}"
    ).format(
        target=sql.Identifier(load.target),
        names=_names(names),
        select=select,
        stage=sql.Identifier(stage),
        joins=sql.SQL(load.joins),
    )
    if load.conflict is None:
        return statement
    updates = [name for name in names if name not in load.conflict]
    assignments = [
        sql.SQL("{name} = EXCLUDED.{name}").format(name=sql.Identifier(name)) for name in updates
    ]
    if load.has_updated_at:
        assignments.append(sql.SQL("updated_at = now()"))
    return sql.SQL(
        "{insert} ON CONFLICT ({conflict}) DO UPDATE SET {assignments} "
        "WHERE ({current}) IS DISTINCT FROM ({incoming}) "
        "RETURNING (xmax = 0) AS inserted"  # xmax = 0: the row was inserted, not updated
    ).format(
        insert=statement,
        conflict=_names(load.conflict),
        assignments=sql.SQL(", ").join(assignments),
        current=_names(updates, "t"),
        incoming=_names(updates, "excluded"),
    )


def _copy_to_stage(cursor: psycopg.Cursor, stage: str, result: TableResult, columns: list[str]):
    cursor.execute(
        sql.SQL("CREATE TEMP TABLE {stage} ({columns}) ON COMMIT DROP").format(
            stage=sql.Identifier(stage),
            columns=sql.SQL(", ").join(
                sql.SQL("{} text").format(sql.Identifier(c)) for c in columns
            ),
        )
    )
    copy_sql = sql.SQL("COPY {stage} ({columns}) FROM STDIN").format(
        stage=sql.Identifier(stage), columns=_names(columns)
    )
    with cursor.copy(copy_sql) as copy:
        for row in result.clean[columns].itertuples(index=False, name=None):
            copy.write_row([value if value != "" else None for value in row])


def load_tables(
    connection: psycopg.Connection, results: dict[str, TableResult]
) -> dict[str, dict[str, int]]:
    """Write every table in one transaction. Returns row counts per table."""
    counts: dict[str, dict[str, int]] = {}
    with connection.transaction(), connection.cursor() as cursor:
        for table, load in LOADS.items():
            result = results[table]
            stage = f"stage_{table}"
            columns = [c for c in result.clean.columns if not c.startswith("_")]
            _copy_to_stage(cursor, stage, result, columns)
            staged = len(result.clean)
            if load.conflict is None:
                cursor.execute(
                    sql.SQL("DELETE FROM {target} WHERE source = 'generated'").format(
                        target=sql.Identifier(load.target)
                    )
                )
                deleted = cursor.rowcount
                cursor.execute(upsert_sql(load, stage))
                counts[table] = {"replaced": deleted, "inserted": cursor.rowcount}
                continue
            cursor.execute(upsert_sql(load, stage))
            flags = [row[0] for row in cursor.fetchall()]
            inserted = sum(flags)
            counts[table] = {
                "inserted": inserted,
                "updated": len(flags) - inserted,
                "unchanged": staged - len(flags),
            }
    return counts


def start_run(connection: psycopg.Connection, source: str, seed: int | None) -> int:
    with connection.transaction():
        row = connection.execute(
            "INSERT INTO etl_runs (status, source, seed) VALUES ('running', %s, %s) RETURNING id",
            (source, seed),
        ).fetchone()
    return row[0]


def finish_run(
    connection: psycopg.Connection,
    run_id: int,
    status: str,
    rows: tuple[int, int, int] = (0, 0, 0),
    report_path: str | None = None,
    error: str | None = None,
) -> None:
    read, loaded, rejected = rows
    with connection.transaction():
        connection.execute(
            "UPDATE etl_runs SET status = %s, finished_at = now(), rows_read = %s, "
            "rows_loaded = %s, rows_rejected = %s, report_path = %s, error_message = %s "
            "WHERE id = %s",
            (status, read, loaded, rejected, report_path, error, run_id),
        )
