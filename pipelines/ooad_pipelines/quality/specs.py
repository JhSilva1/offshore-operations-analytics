"""What a valid row looks like, per input file.

Checks done here: required values, types, ranges, allowed values, text length, references
to other files and unique keys. Rules that combine several columns of one row (for example
"a completed order has a completion date") stay in the database (ADR-0007); if a row breaks
one, the load stops and nothing is written.
"""

from dataclasses import dataclass

from ooad_pipelines.generators import catalog


@dataclass(frozen=True)
class Column:
    name: str
    kind: str  # code | text | enum | int | decimal | date | datetime | bool
    required: bool = True
    allowed: frozenset[str] | None = None  # for enum columns
    minimum: float | None = None
    exclusive_minimum: bool = False  # True: value must be > minimum
    maximum: float | None = None
    max_length: int | None = None
    references: tuple[str, str] | None = None  # (table, column) that must contain the value


@dataclass(frozen=True)
class TableSpec:
    name: str
    columns: tuple[Column, ...]
    key: tuple[str, ...] | None  # natural key used to upsert; None: replaced on each run

    @property
    def column_names(self) -> list[str]:
        return [column.name for column in self.columns]


def _enum(*values: str) -> frozenset[str]:
    return frozenset(values)


VESSEL_STATUS = _enum("operating", "standby", "maintenance", "dry_dock", "inactive")
EQUIPMENT_STATUS = _enum("operational", "degraded", "failed", "under_maintenance", "decommissioned")
CRITICALITY = _enum("low", "medium", "high", "critical")
MISSION_STATUS = _enum("planned", "in_progress", "completed", "cancelled")
ORDER_STATUS = _enum("open", "scheduled", "in_progress", "completed", "cancelled")
HSE_EVENT_TYPES = frozenset(catalog.HSE_RATES_PER_200K)
HSE_SEVERITY = _enum("low", "medium", "high")

SPECS: dict[str, TableSpec] = {
    spec.name: spec
    for spec in (
        TableSpec(
            "vessels",
            (
                Column("code", "code", max_length=20),
                Column("name", "text", max_length=100),
                Column("vessel_type_code", "enum", allowed=frozenset(catalog.VESSEL_TYPES)),
                Column("status", "enum", allowed=VESSEL_STATUS),
                Column("deadweight_t", "decimal", minimum=0, exclusive_minimum=True),
                Column("deck_area_m2", "decimal", False, minimum=0, exclusive_minimum=True),
                Column("fuel_capacity_m3", "decimal", minimum=0, exclusive_minimum=True),
                Column("crew_capacity", "int", minimum=0, exclusive_minimum=True),
                Column("build_year", "int", minimum=1980, maximum=2030),
                Column("home_port", "text", max_length=100),
                Column("is_active", "bool"),
            ),
            key=("code",),
        ),
        TableSpec(
            "equipment",
            (
                Column("code", "code", max_length=30),
                Column("vessel_code", "code", references=("vessels", "code")),
                Column("equipment_type_code", "enum", allowed=frozenset(catalog.EQUIPMENT_TYPES)),
                Column("name", "text", max_length=100),
                Column("manufacturer", "text", max_length=100),
                Column("installed_on", "date"),
                Column("operating_hours", "decimal", minimum=0),
                Column("criticality", "enum", allowed=CRITICALITY),
                Column("status", "enum", allowed=EQUIPMENT_STATUS),
                Column("last_maintenance_at", "datetime", False),
                Column("next_maintenance_due_at", "datetime", False),
            ),
            key=("code",),
        ),
        TableSpec(
            "missions",
            (
                Column("code", "code", max_length=20),
                Column("vessel_code", "code", references=("vessels", "code")),
                Column("mission_type_code", "enum", allowed=frozenset(catalog.MISSION_TYPES)),
                Column("status", "enum", allowed=MISSION_STATUS),
                Column("planned_start", "datetime"),
                Column("planned_end", "datetime"),
                Column("actual_start", "datetime", False),
                Column("actual_end", "datetime", False),
                Column("estimated_cost_usd", "decimal", minimum=0),
                Column("actual_cost_usd", "decimal", False, minimum=0),
                Column("origin", "text", max_length=100),
                Column("destination", "text", max_length=100),
            ),
            key=("code",),
        ),
        TableSpec(
            "fuel_records",
            (
                Column("vessel_code", "code", references=("vessels", "code")),
                Column("record_date", "date"),
                Column("operating_mode", "enum", allowed=frozenset(catalog.OPERATING_MODES)),
                Column("operating_hours", "decimal", minimum=0, exclusive_minimum=True, maximum=24),
                Column("fuel_type", "enum", allowed=_enum("MGO")),
                Column("fuel_consumed_m3", "decimal", minimum=0),
                Column("fuel_price_usd_per_m3", "decimal", minimum=0, exclusive_minimum=True),
                Column("distance_nm", "decimal", False, minimum=0),
                Column("mission_code", "code", False, references=("missions", "code")),
            ),
            key=("vessel_code", "record_date", "operating_mode"),
        ),
        TableSpec(
            "equipment_readings",
            (
                Column("equipment_code", "code", references=("equipment", "code")),
                Column("recorded_at", "datetime"),
                Column("temperature_c", "decimal"),
                Column("pressure_bar", "decimal"),
                Column("vibration_mm_s", "decimal", minimum=0),
                Column("operating_hours", "decimal", minimum=0),
                Column("injected_anomaly", "bool"),
            ),
            key=("equipment_code", "recorded_at"),
        ),
        TableSpec(
            "maintenance_orders",
            (
                Column("code", "code", max_length=20),
                Column("equipment_code", "code", references=("equipment", "code")),
                Column(
                    "maintenance_type_code", "enum", allowed=frozenset(catalog.MAINTENANCE_TYPES)
                ),
                Column("priority", "enum", allowed=CRITICALITY),
                Column("status", "enum", allowed=ORDER_STATUS),
                Column("title", "text", max_length=200),
                Column("description", "text", False),
                Column("failure_mode", "text", False, max_length=100),
                Column("opened_at", "datetime"),
                Column("due_date", "date", False),
                Column("started_at", "datetime", False),
                Column("completed_at", "datetime", False),
                Column("downtime_hours", "decimal", False, minimum=0),
                Column("labor_cost", "decimal", minimum=0),
                Column("parts_cost", "decimal", minimum=0),
            ),
            key=("code",),
        ),
        TableSpec(
            "operational_costs",
            (
                Column("vessel_code", "code", False, references=("vessels", "code")),
                Column("cost_category_code", "enum", allowed=frozenset(catalog.COST_CATEGORIES)),
                Column("cost_center", "text", max_length=20),
                Column("incurred_on", "date"),
                Column("amount", "decimal", minimum=0),
                Column("currency", "enum", allowed=_enum("USD")),
                Column("description", "text", False, max_length=255),
                Column(
                    "maintenance_order_code",
                    "code",
                    False,
                    references=("maintenance_orders", "code"),
                ),
                Column("fuel_record_date", "date", False),
                Column(
                    "fuel_operating_mode",
                    "enum",
                    False,
                    allowed=frozenset(catalog.OPERATING_MODES),
                ),
                # Only generated lines are loaded: the ETL replaces them on every run, and
                # lines typed in the application (source 'manual') are never touched.
                Column("source", "enum", allowed=_enum("generated")),
            ),
            key=None,
        ),
        TableSpec(
            "cost_budgets",
            (
                Column("vessel_code", "code", references=("vessels", "code")),
                Column("cost_category_code", "enum", allowed=frozenset(catalog.COST_CATEGORIES)),
                Column("budget_month", "date"),
                Column("amount", "decimal", minimum=0),
                Column("currency", "enum", allowed=_enum("USD")),
            ),
            key=("vessel_code", "cost_category_code", "budget_month"),
        ),
        TableSpec(
            "hse_worked_hours",
            (
                Column("vessel_code", "code", references=("vessels", "code")),
                Column("month", "date"),
                Column("person_days", "int", minimum=0),
                Column("worked_hours", "decimal", minimum=0),
            ),
            key=("vessel_code", "month"),
        ),
        TableSpec(
            "hse_events",
            (
                Column("code", "code", max_length=20),
                Column("vessel_code", "code", references=("vessels", "code")),
                Column("mission_code", "code", False, references=("missions", "code")),
                Column("equipment_code", "code", False, references=("equipment", "code")),
                Column("occurred_at", "datetime"),
                Column("event_type", "enum", allowed=HSE_EVENT_TYPES),
                Column("severity", "enum", allowed=HSE_SEVERITY),
                Column("title", "text", max_length=200),
                Column("description", "text", False),
                Column("lost_days", "int", False, minimum=0, exclusive_minimum=True),
                Column("status", "enum", allowed=_enum("open", "closed")),
                Column("closed_at", "datetime", False),
            ),
            key=("code",),
        ),
    )
}
