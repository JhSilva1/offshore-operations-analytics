"""Mission rules: delay, lateness and cost variance. Pure functions.

The same definitions are used by analytics/sql/kpi/mission_performance.sql: a completed mission
is on time when it ended on or before its planned end; the cost variance counts completed
missions only (a cancelled mission spent part of its estimate and would distort the figure).
"""

from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

ACTIVE_STATUSES = ("planned", "in_progress")
HOUR = Decimal(3600)


def _hours(seconds: float) -> Decimal:
    return (Decimal(str(seconds)) / HOUR).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def delay_hours(
    status: str, planned_end: datetime, actual_end: datetime | None, now: datetime
) -> Decimal:
    """Hours past the planned end: at completion for a completed mission, so far for one that
    is still planned or in progress. Never negative; 0 for cancelled missions."""
    if status == "completed" and actual_end is not None:
        end = actual_end
    elif status in ACTIVE_STATUSES:
        end = now
    else:
        return Decimal("0.0")
    return max(_hours((end - planned_end).total_seconds()), Decimal("0.0"))


def is_late(status: str, planned_end: datetime, actual_end: datetime | None, now: datetime) -> bool:
    """Completed after its planned end, or still open past it. Compared to the second, not
    on the rounded hours, so it matches the SQL definition."""
    if status == "completed" and actual_end is not None:
        return actual_end > planned_end
    return status in ACTIVE_STATUSES and now > planned_end


def cost_variance_pct(status: str, estimated: Decimal, actual: Decimal | None) -> Decimal | None:
    """(actual - estimated) / estimated x 100, for completed missions only."""
    if status != "completed" or actual is None or estimated == 0:
        return None
    value = (actual - estimated) / estimated * 100
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
