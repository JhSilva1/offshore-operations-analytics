"""Mission rules: delay, lateness and cost variance."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from app.domain.missions import cost_variance_pct, delay_hours, is_late

PLANNED_END = datetime(2026, 6, 10, 6, 0, tzinfo=UTC)
NOW = datetime(2026, 6, 12, 6, 0, tzinfo=UTC)


@pytest.mark.parametrize(
    ("status", "actual_end", "late", "hours"),
    [
        ("completed", PLANNED_END - timedelta(hours=3), False, "0.0"),
        ("completed", PLANNED_END, False, "0.0"),
        ("completed", PLANNED_END + timedelta(hours=7, minutes=30), True, "7.5"),
        ("completed", PLANNED_END + timedelta(minutes=1), True, "0.0"),  # late, rounds to 0.0
        ("in_progress", None, True, "48.0"),  # still running two days past the plan
        ("planned", None, True, "48.0"),  # never started, plan already over
        ("cancelled", None, False, "0.0"),
    ],
)
def test_delay_and_lateness(status, actual_end, late, hours) -> None:
    assert is_late(status, PLANNED_END, actual_end, NOW) is late
    assert delay_hours(status, PLANNED_END, actual_end, NOW) == Decimal(hours)


def test_open_mission_before_its_planned_end_is_not_late() -> None:
    before = PLANNED_END - timedelta(days=1)
    assert not is_late("in_progress", PLANNED_END, None, before)
    assert delay_hours("in_progress", PLANNED_END, None, before) == Decimal("0.0")


@pytest.mark.parametrize(
    ("status", "estimated", "actual", "expected"),
    [
        ("completed", "100000.00", "104540.00", Decimal("4.54")),
        ("completed", "2400.00", "2344.71", Decimal("-2.30")),
        ("completed", "0.00", "10.00", None),
        ("completed", "1000.00", None, None),
        ("cancelled", "1000.00", "60.00", None),  # partial spend would distort the figure
        ("in_progress", "1000.00", None, None),
    ],
)
def test_cost_variance_counts_completed_missions_only(status, estimated, actual, expected) -> None:
    actual_value = Decimal(actual) if actual else None
    assert cost_variance_pct(status, Decimal(estimated), actual_value) == expected
