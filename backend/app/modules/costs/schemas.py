"""Responses of the cost endpoints (permission costs:read; the Viewer role has none).

Amounts are USD decimals sent as JSON strings, equal to the reference SQL.
"""

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from app.core.period import NOTICE, Period

CostCategoryCode = Literal[
    "FUEL", "MAINTENANCE", "CREW", "LOGISTICS", "EQUIPMENT", "SERVICES", "OPERATIONS"
]
CostSource = Literal["generated", "manual"]


class CategoryRow(BaseModel):
    category_code: CostCategoryCode
    category_name: str
    amount_usd: Decimal
    share_pct: Decimal | None


class VesselCostRow(BaseModel):
    vessel_code: str | None = Field(description="null: head office lines without a vessel")
    vessel_name: str | None
    amount_usd: Decimal
    share_pct: Decimal | None


class CostCenterRow(BaseModel):
    cost_center: str
    amount_usd: Decimal
    share_pct: Decimal | None


class CostSummary(BaseModel):
    notice: str = NOTICE
    period: Period
    vessel_code: str | None
    total_operating_cost_usd: Decimal
    by_category: list[CategoryRow] = Field(description="Every category, largest first")
    by_vessel: list[VesselCostRow]
    by_cost_center: list[CostCenterRow]


class BudgetFigures(BaseModel):
    actual_usd: Decimal = Field(description="Cost tied to vessels, compared with the budget")
    budget_usd: Decimal
    budget_variance_pct: Decimal | None = Field(description="Positive: spent more than planned")


class CostMonth(BudgetFigures):
    month: date = Field(description="First day of the slice (the first and last may be partial)")
    end: date
    total_operating_cost_usd: Decimal = Field(description="All lines, head office included")


class CostMonthly(BaseModel):
    notice: str = NOTICE
    period: Period
    vessel_code: str | None
    budget_months_complete: bool = Field(
        description="False when the period does not start and end on the 1st of a month; "
        "a partial month's cost is then compared with a whole month's budget"
    )
    period_total: BudgetFigures
    months: list[CostMonth]


class CostLineOut(BaseModel):
    incurred_on: date
    vessel_code: str | None = Field(description="null: head office line")
    category_code: CostCategoryCode
    cost_center: str
    amount: Decimal
    currency: str
    description: str | None
    source: CostSource
    maintenance_order_code: str | None = Field(description="Set when the cost comes from an order")
    from_fuel_record: bool
