"""What goes into audit_logs.changes for an update: only the fields that changed."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any


def _plain(value: Any) -> Any:
    """JSON-friendly value: dates as ISO text, decimals as text (exact)."""
    if isinstance(value, datetime | date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    return value


def changed_fields(before: dict[str, Any], after: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """{field: {"before": old, "after": new}} for each field whose value changed."""
    return {
        field: {"before": _plain(before.get(field)), "after": _plain(value)}
        for field, value in after.items()
        if before.get(field) != value
    }
