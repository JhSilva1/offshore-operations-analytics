"""Dashboard KPIs: which cards exist, how each one maps to its reference query, and the rules
for periods. Pure Python, no database. The formulas themselves live in the reference SQL
(analytics/sql/kpi/, docs/kpi-catalog.md); this module never recomputes them.
"""

from dataclasses import dataclass
from datetime import date
from typing import Literal

Better = Literal["higher", "lower", "closer_to_zero"]

MAX_PERIOD_DAYS = 5 * 366  # longer periods make the per-vessel comparison slow
EARLIEST_DATE = date(2000, 1, 1)


@dataclass(frozen=True)
class CardSpec:
    key: str
    label: str
    unit: str
    query: str  # file name in analytics/sql/kpi, without .sql
    value_column: str  # the column of the query that is the card's value
    better: Better
    cost_sensitive: bool = False  # needs the costs:read permission


CARDS: tuple[CardSpec, ...] = (
    CardSpec("fleet_utilization", "Fleet utilization", "%", "fleet_utilization",
             "fleet_utilization_pct", "higher"),
    CardSpec("total_operating_cost", "Total operating cost", "USD", "total_operating_cost",
             "total_operating_cost_usd", "lower", cost_sensitive=True),
    CardSpec("budget_variance", "Budget variance", "%", "budget_variance",
             "budget_variance_pct", "closer_to_zero", cost_sensitive=True),
    CardSpec("fuel_consumption", "Fuel consumption", "m3", "fuel_consumption",
             "fuel_consumed_m3", "lower"),
    CardSpec("co2_emissions", "CO2 emissions (estimated)", "t", "co2_emissions",
             "co2_estimated_t", "lower"),
    CardSpec("mtbf", "MTBF", "h", "mtbf", "mtbf_h", "higher"),
    CardSpec("mttr", "MTTR", "h", "mttr", "mttr_h", "lower"),
    CardSpec("maintenance_compliance", "Maintenance compliance", "%", "maintenance_compliance",
             "maintenance_compliance_pct", "higher"),
)  # fmt: skip


class PeriodError(ValueError):
    pass


def _add_months(day: date, months: int) -> date:
    index = day.year * 12 + day.month - 1 + months
    return date(index // 12, index % 12 + 1, 1)


def default_period(today: date) -> tuple[date, date]:
    """The last 12 complete months: [first day 12 months ago, first day of this month)."""
    end = today.replace(day=1)
    return _add_months(end, -12), end


def resolve_period(start: date | None, end: date | None, today: date) -> tuple[date, date]:
    """Fill a missing bound from the default period and check the result."""
    default_start, default_end = default_period(today)
    if start is None and end is None:
        start, end = default_start, default_end
    elif start is None:
        start = _add_months(end.replace(day=1), -12)
    elif end is None:
        end = _add_months(start.replace(day=1), 12)
    if end <= start:
        raise PeriodError("end must be after start (end is exclusive)")
    if start < EARLIEST_DATE:
        raise PeriodError(f"start must be on or after {EARLIEST_DATE.isoformat()}")
    if (end - start).days > MAX_PERIOD_DAYS:
        raise PeriodError("the period can be at most 5 years")
    return start, end


def month_slices(start: date, end: date) -> list[tuple[date, date]]:
    """Calendar-month pieces of [start, end). The first and last may be partial months."""
    slices = []
    current = start
    while current < end:
        next_month = _add_months(current.replace(day=1), 1)
        slices.append((current, min(next_month, end)))
        current = next_month
    return slices


def whole_months(start: date, end: date) -> bool:
    """Budgets are monthly: the variance is only meaningful for whole months."""
    return start.day == 1 and end.day == 1
