"""Maintenance order rules: status workflow, overdue, downtime. Pure functions."""

from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal

OPEN_STATUSES = ("open", "scheduled", "in_progress")
FINAL_STATUSES = ("completed", "cancelled")

# Where an order may go from each status. Completed and cancelled are final.
TRANSITIONS: dict[str, tuple[str, ...]] = {
    "open": ("scheduled", "in_progress", "cancelled"),
    "scheduled": ("open", "in_progress", "cancelled"),
    "in_progress": ("completed", "cancelled"),
    "completed": (),
    "cancelled": (),
}


class OrderRuleError(ValueError):
    pass


def check_transition(current: str, new: str) -> None:
    if new == current:
        return
    if new not in TRANSITIONS[current]:
        allowed = ", ".join(TRANSITIONS[current]) or "none (final status)"
        raise OrderRuleError(f"An order cannot go from {current} to {new}; allowed: {allowed}")


def is_overdue(status: str, due_date: date | None, today: date) -> bool:
    """Still open after its due date (the same rule as analytics/sql/kpi/overdue_orders.sql)."""
    return status in OPEN_STATUSES and due_date is not None and due_date < today


def days_overdue(status: str, due_date: date | None, today: date) -> int:
    return (today - due_date).days if is_overdue(status, due_date, today) else 0


def downtime_hours(started_at: datetime, completed_at: datetime) -> Decimal:
    """Hours between start and completion, 2 decimals (the column's scale)."""
    seconds = Decimal(str((completed_at - started_at).total_seconds()))
    return (seconds / 3600).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def check_failure_mode(maintenance_type: str, failure_mode: str | None) -> None:
    """A corrective order records what failed; other kinds have no failure."""
    if maintenance_type == "CORRECTIVE" and not (failure_mode or "").strip():
        raise OrderRuleError("A corrective order needs a failure_mode")
    if maintenance_type != "CORRECTIVE" and failure_mode:
        raise OrderRuleError("Only corrective orders have a failure_mode")
