"""Bodies of the HSE endpoints. Simulated data: the rates are no benchmark."""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

EventType = Literal[
    "observation",
    "near_miss",
    "first_aid",
    "medical_treatment",
    "lost_time_injury",
    "property_damage",
    "environmental",
]
Severity = Literal["low", "medium", "high"]
EventStatus = Literal["open", "closed"]


class HseRates(BaseModel):
    """Events in the period over the hours worked in its months, x 200,000."""

    worked_hours: Decimal
    events: int
    observations: int
    near_misses: int
    first_aid: int
    medical_treatment: int
    lost_time_injuries: int
    property_damage: int
    environmental: int
    recordable_injuries: int = Field(description="Medical treatment + lost-time injuries")
    lost_days: int
    trir: Decimal | None = Field(description="Recordable injuries per 200,000 hours")
    ltir: Decimal | None = Field(description="Lost-time injuries per 200,000 hours")
    near_miss_rate: Decimal | None = Field(description="Near misses per 200,000 hours")


class HseMonth(BaseModel):
    month: date
    worked_hours: Decimal
    events: int
    observations: int
    near_misses: int
    first_aid: int
    recordable_injuries: int
    lost_time_injuries: int
    damage_and_environment: int
    trir: Decimal | None


class HseVessel(BaseModel):
    vessel_code: str
    vessel_name: str
    worked_hours: Decimal
    events: int
    near_misses: int
    recordable_injuries: int
    lost_time_injuries: int
    lost_days: int
    trir: Decimal | None
    events_rate: Decimal | None = Field(description="All events per 200,000 hours")


class HseSummary(BaseModel):
    """docs/kpi-catalog.md#hse-rates. Same numbers as the reference queries."""

    period_start: date
    period_end: date
    vessel_code: str | None
    rates: HseRates
    months: list[HseMonth]
    vessels: list[HseVessel] = Field(description="Empty when one vessel is asked for")
    last_lost_time_injury_at: datetime | None = Field(
        description="Latest lost-time injury up to now (UTC), whatever the period"
    )
    days_since_lost_time_injury: int | None = Field(
        description="Whole days from that injury to today (UTC); null if none on record"
    )
    open_investigations: int = Field(description="Events still open now, whatever the period")


class HseEventOut(BaseModel):
    code: str
    vessel_code: str
    mission_code: str | None
    equipment_code: str | None
    occurred_at: datetime
    event_type: EventType
    severity: Severity
    title: str
    description: str | None
    lost_days: int | None
    status: EventStatus
    closed_at: datetime | None
