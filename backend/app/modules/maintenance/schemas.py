"""Bodies of the maintenance endpoints. Costs are null for roles without costs:read."""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

MaintenanceTypeCode = Literal["PREVENTIVE", "CORRECTIVE", "PREDICTIVE", "INSPECTION"]
Priority = Literal["low", "medium", "high", "critical"]
OrderStatus = Literal["open", "scheduled", "in_progress", "completed", "cancelled"]


class OrderOut(BaseModel):
    code: str
    equipment_code: str
    vessel_code: str
    maintenance_type: MaintenanceTypeCode
    priority: Priority
    status: OrderStatus
    title: str
    failure_mode: str | None
    opened_at: datetime
    due_date: date | None
    started_at: datetime | None
    completed_at: datetime | None
    downtime_hours: Decimal | None
    labor_cost: Decimal | None = Field(description="null when the role lacks costs:read")
    parts_cost: Decimal | None = Field(description="null when the role lacks costs:read")
    overdue: bool = Field(description="Still open after its due date (today, UTC)")
    days_overdue: int


class OrderDetail(OrderOut):
    description: str | None
    equipment_name: str
    equipment_criticality: str
    vessel_name: str
    costs_restricted: bool


class OrderCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    equipment_code: str = Field(max_length=30, examples=["SIM-PSV-03-ME1"])
    maintenance_type: MaintenanceTypeCode
    priority: Priority = "medium"
    title: str = Field(min_length=3, max_length=200, examples=["Replace fuel injector"])
    description: str | None = Field(default=None, max_length=4000)
    failure_mode: str | None = Field(
        default=None, max_length=100, examples=["Fuel injector failure"]
    )
    due_date: date | None = Field(default=None, description="Not before today")


class OrderUpdate(BaseModel):
    """Only the fields sent change. Status follows the workflow open -> scheduled ->
    in_progress -> completed (or cancelled); completed and cancelled orders cannot change."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {"status": "in_progress"},
                {"status": "completed", "downtime_hours": "6.00", "labor_cost": "1800.00"},
                {"priority": "critical", "due_date": "2026-12-31"},
            ]
        },
    )

    status: OrderStatus | None = None
    priority: Priority | None = None
    title: str | None = Field(default=None, min_length=3, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    failure_mode: str | None = Field(default=None, max_length=100)
    due_date: date | None = None
    downtime_hours: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=8,
        decimal_places=2,
        description="When completing; default: hours from start to completion",
    )
    labor_cost: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)
    parts_cost: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)


class FleetReliability(BaseModel):
    run_hours: Decimal
    failures: int
    mtbf_h: Decimal | None
    repairs: int
    mttr_h: Decimal | None


class EquipmentReliability(BaseModel):
    equipment_code: str
    equipment_name: str
    vessel_code: str
    equipment_type: str
    run_hours: Decimal
    failures: int
    mtbf_h: Decimal | None
    repairs: int
    mttr_h: Decimal | None


class Reliability(BaseModel):
    period_start: date
    period_end: date
    vessel_code: str | None
    fleet: FleetReliability
    equipment: list[EquipmentReliability] = Field(description="Most failures first")
