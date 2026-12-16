"""Generator settings. Everything that changes the output is here, so a run is fully
described by its config (saved in manifest.json next to the CSV files)."""

from dataclasses import dataclass, field
from datetime import UTC, date, datetime


@dataclass(frozen=True)
class GeneratorConfig:
    seed: int = 42
    # Simulated period: 12 complete months. Fixed by default (not "today"), so the same seed
    # always produces the same data, whatever day it runs.
    start: date = date(2025, 12, 1)
    months: int = 12
    # Mix of the 24 vessels by type.
    fleet_mix: dict[str, int] = field(
        default_factory=lambda: {"PSV": 10, "AHTS": 6, "RSV": 3, "OSRV": 3, "CREW": 2}
    )
    dry_dock_vessels: int = 4  # vessels that spend 14-28 days in dry dock during the period
    laid_up_vessels: int = 1  # vessels taken out of service near the end of the period
    corrective_failures: int = 45  # unplanned equipment failures over the period
    inject_quality_issues: bool = True  # add realistic data problems for the ETL to find

    @property
    def end(self) -> date:
        """First day after the period (exclusive end)."""
        year = self.start.year + (self.start.month - 1 + self.months) // 12
        month = (self.start.month - 1 + self.months) % 12 + 1
        return date(year, month, 1)

    @property
    def as_of(self) -> datetime:
        """The simulated 'now': the moment the data export was taken."""
        return datetime(self.end.year, self.end.month, self.end.day, tzinfo=UTC)

    @property
    def days(self) -> int:
        return (self.end - self.start).days
