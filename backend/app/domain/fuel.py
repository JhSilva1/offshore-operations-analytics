"""Rules of the fuel reports. Pure Python, no database. The formulas (fuel per hour, CO2)
live in the reference SQL (analytics/sql/kpi/, docs/kpi-catalog.md)."""

from datetime import date
from typing import Literal

from app.domain.kpi import PeriodError

OperatingMode = Literal["transit", "dp_operation", "standby", "port"]
OPERATING_MODES: tuple[OperatingMode, ...] = ("transit", "dp_operation", "standby", "port")

MAX_DAILY_DAYS = 366  # one row per day: longer periods go month by month


def check_daily_period(start: date, end: date) -> None:
    """A daily series covers at most one year, so the answer stays small."""
    if (end - start).days > MAX_DAILY_DAYS:
        raise PeriodError(
            f"daily values cover at most {MAX_DAILY_DAYS} days; use the monthly values "
            "for a longer period"
        )
