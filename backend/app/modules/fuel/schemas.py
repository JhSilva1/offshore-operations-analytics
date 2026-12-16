"""Responses of the fuel endpoints (permission fuel:read).

Decimals are JSON strings, equal to the reference SQL. Fuel prices and costs are null for
roles without costs:read (Viewer).
"""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field

from app.core.period import NOTICE, Period
from app.domain.fuel import OperatingMode


class FuelTotals(BaseModel):
    fuel_consumed_m3: Decimal
    operating_hours: Decimal = Field(description="Hours at sea; port hours are left out")
    fuel_m3_per_operating_hour: Decimal | None
    co2_estimated_t: Decimal = Field(description="Estimate, not a reported figure")


class ModeRow(BaseModel):
    operating_mode: OperatingMode
    fuel_consumed_m3: Decimal
    operating_hours: Decimal = Field(description="All hours in this mode, port included")
    fuel_m3_per_hour: Decimal | None
    share_pct: Decimal | None = Field(description="Share of the period's fuel")


class FuelSummary(BaseModel):
    notice: str = NOTICE
    period: Period
    vessel_code: str | None
    totals: FuelTotals
    by_mode: list[ModeRow]


class FuelDay(BaseModel):
    day: date
    fuel_consumed_m3: Decimal
    operating_hours: Decimal
    fuel_m3_per_operating_hour: Decimal | None
    co2_estimated_t: Decimal


class FuelDaily(BaseModel):
    notice: str = NOTICE
    period: Period
    vessel_code: str | None
    days: list[FuelDay] = Field(description="Only days with fuel records")


class FuelMonth(FuelTotals):
    month: date = Field(description="First day of the slice (the first and last may be partial)")
    end: date


class FuelMonthly(BaseModel):
    notice: str = NOTICE
    period: Period
    vessel_code: str | None
    months: list[FuelMonth]


class FuelRecordOut(BaseModel):
    vessel_code: str
    record_date: date
    operating_mode: OperatingMode
    operating_hours: Decimal
    fuel_type: str
    fuel_consumed_m3: Decimal
    distance_nm: Decimal | None
    mission_code: str | None
    fuel_price_usd_per_m3: Decimal | None = Field(description="null when the role lacks costs:read")
    fuel_cost_usd: Decimal | None = Field(description="null when the role lacks costs:read")
