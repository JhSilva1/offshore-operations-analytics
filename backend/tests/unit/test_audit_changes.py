"""Audit trail content for updates: only the fields that changed, as JSON-friendly values."""

from datetime import UTC, datetime
from decimal import Decimal

from app.domain.audit import changed_fields


def test_only_changed_fields_are_kept() -> None:
    before = {"role": "Viewer", "is_active": True}
    after = {"role": "Data Analyst", "is_active": True}
    assert changed_fields(before, after) == {"role": {"before": "Viewer", "after": "Data Analyst"}}


def test_nothing_changed_gives_an_empty_record() -> None:
    assert changed_fields({"a": 1}, {"a": 1}) == {}


def test_dates_and_decimals_become_text() -> None:
    moment = datetime(2026, 12, 16, 12, 0, tzinfo=UTC)
    changes = changed_fields(
        {"at": None, "cost": Decimal("1.10")}, {"at": moment, "cost": Decimal("2.50")}
    )
    assert changes == {
        "at": {"before": None, "after": "2026-12-16T12:00:00+00:00"},
        "cost": {"before": "1.10", "after": "2.50"},
    }
