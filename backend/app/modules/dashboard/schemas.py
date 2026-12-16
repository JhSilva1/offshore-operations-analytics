"""Responses of the dashboard endpoints.

Numbers are decimals sent as JSON strings (for example "54.5"), so no digit is lost on the way:
the value equals the reference SQL exactly. A value is null when there is nothing to divide by,
or when the user's role may not see costs (restricted).
"""

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

NOTICE = "Simulated data for a portfolio project; not real company data."


class Period(BaseModel):
    start: date
    end: date = Field(description="Exclusive: the period ends the day before")


class KpiCard(BaseModel):
    key: str
    label: str
    unit: str
    better: Literal["higher", "lower", "closer_to_zero"]
    value: Decimal | None
    restricted: bool = Field(description="True when the role lacks costs:read; value is then null")
    details: dict[str, Decimal | int | None] = Field(
        description="The other columns of the reference query, e.g. the numerator and denominator"
    )


class DashboardKpis(BaseModel):
    notice: str = NOTICE
    period: Period
    vessel_code: str | None
    budget_months_complete: bool = Field(
        description="False when the period does not start and end on the 1st of a month; "
        "budget variance then compares part of a month's budget with whole-month budgets"
    )
    cards: list[KpiCard]
    overdue_orders: int = Field(description="Open orders past their due date, at the period end")


class MonthlyPoint(BaseModel):
    month: date = Field(description="First day of the slice (the first and last may be partial)")
    end: date
    fleet_utilization_pct: Decimal | None
    fuel_consumed_m3: Decimal
    co2_estimated_t: Decimal
    total_operating_cost_usd: Decimal | None
    actual_usd: Decimal | None = Field(description="Cost tied to vessels, compared with the budget")
    budget_usd: Decimal | None


class MonthlyTrend(BaseModel):
    notice: str = NOTICE
    period: Period
    vessel_code: str | None
    costs_restricted: bool
    months: list[MonthlyPoint]


class VesselRow(BaseModel):
    vessel_code: str
    vessel_name: str
    vessel_type: str
    status: str
    fleet_utilization_pct: Decimal | None
    fuel_consumed_m3: Decimal
    fuel_m3_per_operating_hour: Decimal | None
    total_operating_cost_usd: Decimal | None
    budget_variance_pct: Decimal | None


class VesselComparison(BaseModel):
    notice: str = NOTICE
    period: Period
    costs_restricted: bool
    vessels: list[VesselRow]
