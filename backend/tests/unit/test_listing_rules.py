"""Sorting, search patterns, CSV safety and vessel status rules."""

from decimal import Decimal

import pytest

from app.domain.fleet import is_active_for
from app.domain.listing import SortError, csv_safe, like_pattern, parse_sort

FIELDS = ("code", "name", "build_year")


def test_sort_ascending_descending_and_default() -> None:
    assert parse_sort("name", FIELDS, "code") == ("name", False)
    assert parse_sort("-build_year", FIELDS, "code") == ("build_year", True)
    assert parse_sort(None, FIELDS, "code") == ("code", False)


@pytest.mark.parametrize("value", ["password_hash", "name; DROP TABLE vessels", "--name"])
def test_sort_accepts_only_listed_fields(value) -> None:
    with pytest.raises(SortError):
        parse_sort(value, FIELDS, "code")


def test_search_wildcards_typed_by_the_user_are_literal() -> None:
    assert like_pattern(" PSV ") == "%PSV%"
    assert like_pattern("50%_off") == "%50\\%\\_off%"
    assert like_pattern("a\\b") == "%a\\\\b%"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ('=HYPERLINK("http://evil")', '\'=HYPERLINK("http://evil")'),
        ("+1+1", "'+1+1"),
        ("-cmd", "'-cmd"),
        ("@SUM(A1)", "'@SUM(A1)"),
        ("Atlantic Petrel", "Atlantic Petrel"),
        (Decimal("-12.50"), "-12.50"),
        (2014, "2014"),
        (True, "true"),
        (None, ""),
    ],
)
def test_csv_cells_cannot_become_formulas(value, expected) -> None:
    assert csv_safe(value) == expected


def test_only_an_inactive_vessel_is_not_active() -> None:
    assert not is_active_for("inactive")
    for status in ("operating", "standby", "maintenance", "dry_dock"):
        assert is_active_for(status)
