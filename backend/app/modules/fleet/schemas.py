"""Request and response bodies of the fleet endpoints. Limits mirror the database CHECKs."""

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.domain.fleet import CODE_PATTERN

Status = Literal["operating", "standby", "maintenance", "dry_dock", "inactive"]
VesselTypeCode = Literal["PSV", "AHTS", "RSV", "OSRV", "CREW"]


class VesselOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    name: str
    vessel_type: str
    status: Status
    is_active: bool
    deadweight_t: Decimal
    deck_area_m2: Decimal | None
    fuel_capacity_m3: Decimal
    crew_capacity: int
    build_year: int
    home_port: str
    updated_at: datetime


class CurrentMission(BaseModel):
    code: str
    mission_type: str
    started_at: datetime
    planned_end: datetime


class VesselDetail(VesselOut):
    vessel_type_name: str
    equipment_count: int
    open_maintenance_orders: int
    current_mission: CurrentMission | None


class _VesselFields(BaseModel):
    model_config = ConfigDict(extra="forbid")  # unknown fields are an error, not ignored

    name: str = Field(min_length=2, max_length=100, examples=["Atlantic Petrel"])
    vessel_type: VesselTypeCode
    status: Status = "standby"
    deadweight_t: Decimal = Field(gt=0, max_digits=10, decimal_places=2, examples=["4200.00"])
    deck_area_m2: Decimal | None = Field(default=None, gt=0, max_digits=8, decimal_places=2)
    fuel_capacity_m3: Decimal = Field(gt=0, max_digits=8, decimal_places=2, examples=["950.00"])
    crew_capacity: int = Field(gt=0, le=500, examples=[22])
    build_year: int = Field(ge=1980, le=2030, examples=[2014])
    home_port: str = Field(min_length=2, max_length=100, examples=["Base Alfa (fictitious)"])


class VesselCreate(_VesselFields):
    code: str = Field(pattern=CODE_PATTERN, examples=["SIM-PSV-11"])


class VesselUpdate(BaseModel):
    """Only the fields sent are changed. The code cannot change (other data points to it)."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {"status": "maintenance"},
                {"name": "Silver Heron II", "home_port": "Base Bravo (fictitious)"},
            ]
        },
    )

    name: str | None = Field(default=None, min_length=2, max_length=100)
    vessel_type: VesselTypeCode | None = None
    status: Status | None = None
    deadweight_t: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=2)
    deck_area_m2: Decimal | None = Field(default=None, gt=0, max_digits=8, decimal_places=2)
    fuel_capacity_m3: Decimal | None = Field(default=None, gt=0, max_digits=8, decimal_places=2)
    crew_capacity: int | None = Field(default=None, gt=0, le=500)
    build_year: int | None = Field(default=None, ge=1980, le=2030)
    home_port: str | None = Field(default=None, min_length=2, max_length=100)
