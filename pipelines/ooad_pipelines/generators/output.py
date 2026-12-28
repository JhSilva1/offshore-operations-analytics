"""Formats the simulated world as CSV rows and writes the files and the manifest."""

import csv
import hashlib
import json
from dataclasses import asdict
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

DISCLAIMER = (
    "SIMULATED DATA for a portfolio project. Not real data from any company or vessel, "
    "and not official industry parameters."
)

COLUMNS = {
    "vessels": (
        "code", "name", "vessel_type_code", "status", "deadweight_t", "deck_area_m2",
        "fuel_capacity_m3", "crew_capacity", "build_year", "home_port", "is_active",
    ),
    "equipment": (
        "code", "vessel_code", "equipment_type_code", "name", "manufacturer", "installed_on",
        "operating_hours", "criticality", "status", "last_maintenance_at",
        "next_maintenance_due_at",
    ),
    "missions": (
        "code", "vessel_code", "mission_type_code", "status", "planned_start", "planned_end",
        "actual_start", "actual_end", "estimated_cost_usd", "actual_cost_usd", "origin",
        "destination",
    ),
    "fuel_records": (
        "vessel_code", "record_date", "operating_mode", "operating_hours", "fuel_type",
        "fuel_consumed_m3", "fuel_price_usd_per_m3", "distance_nm", "mission_code",
    ),
    "equipment_readings": (
        "equipment_code", "recorded_at", "temperature_c", "pressure_bar", "vibration_mm_s",
        "operating_hours", "injected_anomaly",
    ),
    "maintenance_orders": (
        "code", "equipment_code", "maintenance_type_code", "priority", "status", "title",
        "description", "failure_mode", "opened_at", "due_date", "started_at", "completed_at",
        "downtime_hours", "labor_cost", "parts_cost",
    ),
    "operational_costs": (
        "vessel_code", "cost_category_code", "cost_center", "incurred_on", "amount", "currency",
        "description", "maintenance_order_code", "fuel_record_date", "fuel_operating_mode",
        "source",
    ),
    "cost_budgets": ("vessel_code", "cost_category_code", "budget_month", "amount", "currency"),
    "hse_worked_hours": ("vessel_code", "month", "person_days", "worked_hours"),
    "hse_events": (
        "code", "vessel_code", "mission_code", "equipment_code", "occurred_at", "event_type",
        "severity", "title", "description", "lost_days", "status", "closed_at",
    ),
}  # fmt: skip


def format_value(value: object) -> str:
    match value:
        case None:
            return ""
        case bool():
            return "true" if value else "false"
        case datetime():
            return value.isoformat(timespec="seconds")
        case date():
            return value.isoformat()
        case Decimal():
            return f"{value:.2f}"
        case float():
            return repr(value)
        case _:
            return str(value)


def format_rows(table: str, rows: list[dict]) -> list[dict[str, str]]:
    return [{column: format_value(row[column]) for column in COLUMNS[table]} for row in rows]


def write_csv(path: Path, table: str, rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS[table], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_issues(path: Path, issues: list[dict]) -> None:
    fields = ("table", "row", "column", "issue", "original_value", "injected_value")
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(issues)


def write_manifest(path: Path, manifest: dict) -> None:
    def default(value: object) -> object:
        if isinstance(value, date | datetime):
            return value.isoformat()
        if hasattr(value, "__dataclass_fields__"):
            return asdict(value)
        raise TypeError(type(value))

    text = json.dumps(manifest, indent=2, sort_keys=True, default=default, ensure_ascii=False)
    path.write_text(text + "\n", encoding="utf-8", newline="\n")
