"""Simulated offshore missions.

A vessel cannot run two missions at the same time. The database enforces this with an
EXCLUDE constraint (needs the btree_gist extension from migration 0001): no two
non-cancelled missions of the same vessel may have overlapping time ranges.
"""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Numeric,
    String,
    text,
)
from sqlalchemy.dialects.postgresql import ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.mixins import TimestampMixin
from app.modules.fleet.models import Vessel


class MissionType(Base):
    """Kind of job a vessel performs: supply run, anchor handling, ROV support, ..."""

    __tablename__ = "mission_types"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    code: Mapped[str] = mapped_column(String(30), unique=True)
    name: Mapped[str] = mapped_column(String(100))


class Mission(TimestampMixin, Base):
    """A job performed by one vessel, with planned and actual dates and costs."""

    __tablename__ = "missions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('planned', 'in_progress', 'completed', 'cancelled')", name="status_valid"
        ),
        CheckConstraint("planned_end > planned_start", name="planned_range_valid"),
        CheckConstraint(
            "actual_end IS NULL OR (actual_start IS NOT NULL AND actual_end > actual_start)",
            name="actual_range_valid",
        ),
        CheckConstraint(
            "status <> 'completed' OR (actual_start IS NOT NULL AND actual_end IS NOT NULL)",
            name="completed_has_dates",
        ),
        CheckConstraint(
            "estimated_cost_usd >= 0 AND (actual_cost_usd IS NULL OR actual_cost_usd >= 0)",
            name="costs_not_negative",
        ),
        ExcludeConstraint(
            ("vessel_id", "="),
            (
                text(
                    "tstzrange(COALESCE(actual_start, planned_start), "
                    "COALESCE(actual_end, planned_end), '[)')"
                ),
                "&&",
            ),
            name="ex_missions_vessel_no_overlap",
            using="gist",
            where=text("status <> 'cancelled'"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    vessel_id: Mapped[int] = mapped_column(
        ForeignKey("vessels.id", ondelete="RESTRICT"), index=True
    )
    mission_type_id: Mapped[int] = mapped_column(
        ForeignKey("mission_types.id", ondelete="RESTRICT"), index=True
    )
    status: Mapped[str] = mapped_column(String(20), server_default="planned")
    planned_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    planned_end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    actual_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    actual_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    estimated_cost_usd: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    actual_cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    origin: Mapped[str] = mapped_column(String(100))  # fictitious base
    destination: Mapped[str] = mapped_column(String(100))  # fictitious offshore unit

    vessel: Mapped[Vessel] = relationship()
    mission_type: Mapped[MissionType] = relationship()
