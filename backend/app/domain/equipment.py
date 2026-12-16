"""Equipment rules: compare a sensor reading with the type's SIMULATED normal ranges.

The ranges come from migration 0003 and were invented for this project; they are not
manufacturer data. A reading outside its range is a warning, not a diagnosis.
"""

from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

Flag = Literal["ok", "low", "high"]

EQUIPMENT_STATUSES = ("operational", "degraded", "failed", "under_maintenance", "decommissioned")
CRITICALITIES = ("low", "medium", "high", "critical")


@dataclass(frozen=True)
class Ranges:
    temperature_min_c: Decimal
    temperature_max_c: Decimal
    pressure_min_bar: Decimal
    pressure_max_bar: Decimal
    vibration_max_mm_s: Decimal


def _flag(value: Decimal, low: Decimal | None, high: Decimal) -> Flag:
    if low is not None and value < low:
        return "low"
    if value > high:
        return "high"
    return "ok"


def reading_flags(
    temperature_c: Decimal, pressure_bar: Decimal, vibration_mm_s: Decimal, ranges: Ranges
) -> dict[str, Flag]:
    """Each measure against its range. Vibration has only an upper limit."""
    return {
        "temperature": _flag(temperature_c, ranges.temperature_min_c, ranges.temperature_max_c),
        "pressure": _flag(pressure_bar, ranges.pressure_min_bar, ranges.pressure_max_bar),
        "vibration": _flag(vibration_mm_s, None, ranges.vibration_max_mm_s),
    }


def health(flags: dict[str, Flag] | None) -> Literal["normal", "warning", "no_data"]:
    if flags is None:
        return "no_data"
    return "normal" if all(flag == "ok" for flag in flags.values()) else "warning"
