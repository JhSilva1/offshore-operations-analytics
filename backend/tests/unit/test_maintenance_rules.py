"""Order workflow, overdue rule, downtime and failure mode."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest

from app.domain.maintenance import (
    OrderRuleError,
    check_failure_mode,
    check_transition,
    days_overdue,
    downtime_hours,
    is_overdue,
)

TODAY = date(2026, 12, 16)


@pytest.mark.parametrize(
    ("current", "new"),
    [
        ("open", "scheduled"),
        ("open", "in_progress"),
        ("open", "cancelled"),
        ("scheduled", "open"),
        ("scheduled", "in_progress"),
        ("in_progress", "completed"),
        ("in_progress", "cancelled"),
        ("open", "open"),  # no change is always fine
    ],
)
def test_allowed_transitions(current, new) -> None:
    check_transition(current, new)


@pytest.mark.parametrize(
    ("current", "new"),
    [
        ("open", "completed"),  # work must start before it is completed
        ("scheduled", "completed"),
        ("in_progress", "open"),
        ("completed", "in_progress"),
        ("cancelled", "open"),
    ],
)
def test_refused_transitions(current, new) -> None:
    with pytest.raises(OrderRuleError, match=f"from {current} to {new}"):
        check_transition(current, new)


def test_overdue_means_still_open_after_the_due_date() -> None:
    assert is_overdue("open", date(2026, 12, 15), TODAY)
    assert is_overdue("in_progress", date(2026, 12, 1), TODAY)
    assert not is_overdue("open", TODAY, TODAY)  # due today is not late yet
    assert not is_overdue("completed", date(2026, 12, 1), TODAY)
    assert not is_overdue("open", None, TODAY)
    assert days_overdue("scheduled", date(2026, 12, 6), TODAY) == 10
    assert days_overdue("cancelled", date(2026, 12, 6), TODAY) == 0


def test_downtime_is_hours_between_start_and_completion() -> None:
    start = datetime(2026, 12, 16, 8, 0, tzinfo=UTC)
    assert downtime_hours(start, start + timedelta(hours=2, minutes=20)) == Decimal("2.33")
    assert downtime_hours(start, start) == Decimal("0.00")


def test_failure_mode_only_for_corrective_orders() -> None:
    check_failure_mode("CORRECTIVE", "Bearing wear")
    check_failure_mode("PREVENTIVE", None)
    with pytest.raises(OrderRuleError, match="needs a failure_mode"):
        check_failure_mode("CORRECTIVE", "  ")
    with pytest.raises(OrderRuleError, match="Only corrective"):
        check_failure_mode("INSPECTION", "Bearing wear")
