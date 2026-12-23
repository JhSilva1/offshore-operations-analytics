"""Responses of the equipment endpoints. Read-only in the MVP (decision D11).

The generator's answer key (equipment_readings.injected_anomaly) is never exposed: it exists
only to measure the anomaly detection of phase 6. What the API shows instead are the flags of
that detection (table equipment_anomalies, written by the pipelines).
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

Status = Literal["operational", "degraded", "failed", "under_maintenance", "decommissioned"]
Criticality = Literal["low", "medium", "high", "critical"]
EquipmentTypeCode = Literal["MAIN_ENGINE", "GENERATOR", "PUMP", "COMPRESSOR", "HYDRAULIC", "AUX"]
Flag = Literal["ok", "low", "high"]
AnomalyKind = Literal["spike", "drift"]
Sensor = Literal["temperature", "pressure", "vibration"]


class EquipmentOut(BaseModel):
    code: str
    name: str
    vessel_code: str
    equipment_type: str
    manufacturer: str
    criticality: Criticality
    status: Status
    operating_hours: Decimal
    installed_on: date
    last_maintenance_at: datetime | None
    next_maintenance_due_at: datetime | None


class NormalRanges(BaseModel):
    """SIMULATED normal operating ranges of the type (not manufacturer data)."""

    temperature_min_c: Decimal
    temperature_max_c: Decimal
    pressure_min_bar: Decimal
    pressure_max_bar: Decimal
    vibration_max_mm_s: Decimal
    maintenance_interval_hours: int


class ReadingOut(BaseModel):
    recorded_at: datetime
    temperature_c: Decimal
    pressure_bar: Decimal
    vibration_mm_s: Decimal
    operating_hours: Decimal


class LatestReading(ReadingOut):
    flags: dict[str, Flag] = Field(description="Each measure against the simulated range")


class EquipmentDetail(EquipmentOut):
    vessel_name: str
    equipment_type_name: str
    normal_ranges: NormalRanges
    latest_reading: LatestReading | None
    health: Literal["normal", "warning", "no_data"] = Field(
        description="warning when the latest reading is outside a simulated range"
    )
    open_maintenance_orders: int
    anomalies_last_30_days: int = Field(
        description="Readings flagged by the anomaly detection in the 30 days up to the latest one"
    )


class ReadingSeries(BaseModel):
    equipment_code: str
    start: datetime
    end: datetime = Field(description="Exclusive")
    normal_ranges: NormalRanges
    readings: list[ReadingOut]
    truncated: bool = Field(description="True when more readings exist than `limit`")


class AnomalyOut(BaseModel):
    recorded_at: datetime
    kind: AnomalyKind = Field(
        description="spike: one sensor far from its recent baseline. drift: temperature, pressure "
        "and vibration moving together the way wear moves them"
    )
    sensor: Sensor = Field(description="The sensor that moved most")
    value: Decimal = Field(description="That sensor's reading, in its unit")
    baseline: Decimal = Field(description="Its usual value: median of the earlier readings")
    score: Decimal = Field(
        description="spike: robust standard deviations from the baseline. drift: smoothed health "
        "index (flagged above 1.5)"
    )


class AnomalySeries(BaseModel):
    equipment_code: str
    start: datetime
    end: datetime = Field(description="Exclusive")
    detector_version: str | None = Field(description="None when nothing is flagged in the window")
    anomalies: list[AnomalyOut] = Field(description="Oldest first")
    truncated: bool = Field(description="True when more flags exist than `limit`")
