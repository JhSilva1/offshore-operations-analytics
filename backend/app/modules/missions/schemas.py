"""Bodies of the mission endpoints. Costs are null for roles without costs:read."""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

MissionTypeCode = Literal[
    "SUPPLY", "ANCHOR_HANDLING", "ROV_SUPPORT", "TOWING", "STANDBY_RESCUE", "CREW_TRANSFER"
]
MissionStatus = Literal["planned", "in_progress", "completed", "cancelled"]


class MissionOut(BaseModel):
    code: str
    vessel_code: str
    mission_type: MissionTypeCode
    status: MissionStatus
    origin: str
    destination: str
    planned_start: datetime
    planned_end: datetime
    actual_start: datetime | None
    actual_end: datetime | None
    late: bool = Field(
        description="Completed after the planned end, or still open past it (now, UTC)"
    )
    delay_hours: Decimal = Field(description="Hours past the planned end; 0 if not late")
    estimated_cost_usd: Decimal | None = Field(description="null when the role lacks costs:read")
    actual_cost_usd: Decimal | None = Field(description="null when the role lacks costs:read")
    cost_variance_pct: Decimal | None = Field(
        description="Completed missions only; null when the role lacks costs:read"
    )


class MissionDetail(MissionOut):
    vessel_name: str
    mission_type_name: str
    fuel_consumed_m3: Decimal = Field(description="Fuel records linked to this mission")
    fuel_records: int
    costs_restricted: bool


class PerformanceRow(BaseModel):
    missions_completed: int
    completed_on_time: int
    on_time_pct: Decimal | None
    avg_delay_hours: Decimal | None
    estimated_cost_usd: Decimal | None = Field(description="null when the role lacks costs:read")
    actual_cost_usd: Decimal | None = Field(description="null when the role lacks costs:read")
    cost_variance_pct: Decimal | None = Field(description="null when the role lacks costs:read")


class TypePerformance(PerformanceRow):
    mission_type: MissionTypeCode
    mission_type_name: str


class Performance(BaseModel):
    """Completed missions that ended in [period_start, period_end). Same definitions as
    analytics/sql/kpi/mission_performance.sql (docs/kpi-catalog.md)."""

    period_start: date
    period_end: date
    vessel_code: str | None
    fleet: PerformanceRow
    by_type: list[TypePerformance]
    status_counts: dict[MissionStatus, int] = Field(
        description="All missions with a planned start in the period, by current status"
    )
    costs_restricted: bool


class TimelineBar(BaseModel):
    code: str
    mission_type: MissionTypeCode
    status: MissionStatus
    start: datetime = Field(description="Actual start, or planned start if not started")
    end: datetime = Field(description="Actual end, or planned end if not ended")
    # an open mission past its planned end keeps end = planned_end and has late = true
    planned_start: datetime
    planned_end: datetime
    late: bool


class TimelineLane(BaseModel):
    vessel_code: str
    vessel_name: str
    missions: list[TimelineBar]


class Timeline(BaseModel):
    """Missions that overlap [start, end), one lane per active vessel, cancelled left out."""

    start: date
    end: date
    now: datetime
    lanes: list[TimelineLane]
