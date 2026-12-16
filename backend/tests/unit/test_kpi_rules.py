"""Dashboard period rules and the link between each card and its reference query."""

from datetime import date

import pytest

from app.domain.kpi import (
    CARDS,
    PeriodError,
    default_period,
    month_slices,
    resolve_period,
    whole_months,
)
from app.modules.dashboard.repository import KPI_SQL_DIR

TODAY = date(2026, 12, 16)


def test_default_period_is_the_last_twelve_complete_months() -> None:
    assert default_period(TODAY) == (date(2025, 12, 1), date(2026, 12, 1))
    assert default_period(date(2027, 1, 31)) == (date(2026, 1, 1), date(2027, 1, 1))


def test_missing_bounds_are_filled_with_twelve_months() -> None:
    assert resolve_period(None, None, TODAY) == (date(2025, 12, 1), date(2026, 12, 1))
    assert resolve_period(date(2026, 3, 1), None, TODAY) == (date(2026, 3, 1), date(2027, 3, 1))
    assert resolve_period(None, date(2026, 6, 1), TODAY) == (date(2025, 6, 1), date(2026, 6, 1))
    assert resolve_period(date(2026, 3, 5), date(2026, 3, 6), TODAY) == (
        date(2026, 3, 5),
        date(2026, 3, 6),
    )


@pytest.mark.parametrize(
    ("start", "end", "message"),
    [
        (date(2026, 5, 1), date(2026, 5, 1), "end must be after start"),
        (date(2026, 5, 1), date(2026, 1, 1), "end must be after start"),
        (date(1999, 1, 1), date(2000, 1, 1), "on or after 2000-01-01"),
        (date(2010, 1, 1), date(2026, 1, 1), "at most 5 years"),
    ],
)
def test_invalid_periods_are_refused(start, end, message) -> None:
    with pytest.raises(PeriodError, match=message):
        resolve_period(start, end, TODAY)


def test_month_slices_follow_the_calendar() -> None:
    assert month_slices(date(2026, 1, 1), date(2026, 3, 1)) == [
        (date(2026, 1, 1), date(2026, 2, 1)),
        (date(2026, 2, 1), date(2026, 3, 1)),
    ]
    assert month_slices(date(2026, 1, 15), date(2026, 2, 10)) == [
        (date(2026, 1, 15), date(2026, 2, 1)),
        (date(2026, 2, 1), date(2026, 2, 10)),
    ]
    assert len(month_slices(date(2025, 12, 1), date(2026, 12, 1))) == 12


def test_whole_months() -> None:
    assert whole_months(date(2026, 1, 1), date(2026, 4, 1))
    assert not whole_months(date(2026, 1, 15), date(2026, 4, 1))


def test_eight_cards_each_with_a_reference_query() -> None:
    assert len(CARDS) == 8
    assert len({card.key for card in CARDS}) == 8
    for card in CARDS:
        sql = (KPI_SQL_DIR / f"{card.query}.sql").read_text(encoding="utf-8")
        assert f"AS {card.value_column}" in sql, card.key
    assert {card.key for card in CARDS if card.cost_sensitive} == {
        "total_operating_cost",
        "budget_variance",
    }
