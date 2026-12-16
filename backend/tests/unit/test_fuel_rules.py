"""Rules of the fuel reports (app/domain/fuel.py)."""

from datetime import date, timedelta

import pytest

from app.domain.fuel import MAX_DAILY_DAYS, OPERATING_MODES, check_daily_period
from app.domain.kpi import PeriodError


def test_daily_period_up_to_the_limit_is_accepted() -> None:
    start = date(2024, 1, 1)
    check_daily_period(start, start + timedelta(days=MAX_DAILY_DAYS))


def test_daily_period_over_the_limit_is_refused() -> None:
    start = date(2024, 1, 1)
    with pytest.raises(PeriodError, match="monthly"):
        check_daily_period(start, start + timedelta(days=MAX_DAILY_DAYS + 1))


def test_operating_modes_match_the_database_check() -> None:
    # fuel_records.operating_mode_valid (migration 0002) allows exactly these four
    assert OPERATING_MODES == ("transit", "dp_operation", "standby", "port")
