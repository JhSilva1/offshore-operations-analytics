"""A reading against the simulated normal ranges of its equipment type."""

from decimal import Decimal

from app.domain.equipment import Ranges, health, reading_flags

MAIN_ENGINE = Ranges(
    Decimal("70"), Decimal("95"), Decimal("3"), Decimal("6"), Decimal("11.2")
)  # simulated, migration 0003


def test_reading_inside_every_range_is_normal() -> None:
    flags = reading_flags(Decimal("82.5"), Decimal("4.5"), Decimal("4.0"), MAIN_ENGINE)
    assert flags == {"temperature": "ok", "pressure": "ok", "vibration": "ok"}
    assert health(flags) == "normal"


def test_limits_themselves_are_still_ok() -> None:
    assert set(
        reading_flags(Decimal("70"), Decimal("6"), Decimal("11.2"), MAIN_ENGINE).values()
    ) == {"ok"}


def test_values_outside_are_low_or_high() -> None:
    flags = reading_flags(Decimal("96"), Decimal("2.9"), Decimal("12.0"), MAIN_ENGINE)
    assert flags == {"temperature": "high", "pressure": "low", "vibration": "high"}
    assert health(flags) == "warning"


def test_vibration_has_no_lower_limit() -> None:
    assert (
        reading_flags(Decimal("80"), Decimal("4"), Decimal("0"), MAIN_ENGINE)["vibration"] == "ok"
    )


def test_no_reading_means_no_data() -> None:
    assert health(None) == "no_data"
