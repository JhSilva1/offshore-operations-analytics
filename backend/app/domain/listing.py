"""Rules shared by the list endpoints: sorting, text search and CSV export. Pure functions."""

import re
from decimal import Decimal

CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


class SortError(ValueError):
    pass


def parse_sort(value: str | None, allowed: tuple[str, ...], default: str) -> tuple[str, bool]:
    """'name' sorts ascending, '-name' descending. Only fields in `allowed` are accepted,
    so user input never reaches ORDER BY as free text. Returns (field, descending)."""
    raw = (value or default).strip()
    descending = raw.startswith("-")
    field = raw[1:] if descending else raw
    if field not in allowed:
        raise SortError(f"sort must be one of: {', '.join(allowed)} (prefix - for descending)")
    return field, descending


def like_pattern(text: str) -> str:
    """A LIKE pattern that matches `text` anywhere. % and _ typed by the user are matched
    literally instead of acting as wildcards (the query uses ESCAPE '\\')."""
    escaped = re.sub(r"([\\%_])", r"\\\1", text.strip())
    return f"%{escaped}%"


def csv_safe(value: object) -> str:
    """A cell value that a spreadsheet will not run as a formula (CSV injection).

    Text starting with =, +, -, @, tab or carriage return gets a leading apostrophe.
    Numbers are written as they are, so negative numbers stay numbers.
    """
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int | float | Decimal):
        return str(value)
    text = str(value)
    if text.startswith(CSV_FORMULA_PREFIXES):
        return "'" + text
    return text
