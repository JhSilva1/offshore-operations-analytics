"""Vessels and vessel types. All vessels are fictitious (codes start with SIM-)."""

from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Identity,
    Numeric,
    SmallInteger,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.mixins import TimestampMixin

VESSEL_STATUSES = ("operating", "standby", "maintenance", "dry_dock", "inactive")


class VesselType(Base):
    """PSV, AHTS, RSV, OSRV, CREW. See docs/data-dictionary.md for what each one does."""

    __tablename__ = "vessel_types"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    code: Mapped[str] = mapped_column(String(10), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(Text)


class Vessel(TimestampMixin, Base):
    """A fictitious offshore support vessel and its current operational status."""

    __tablename__ = "vessels"
    __table_args__ = (
        CheckConstraint("code LIKE 'SIM-%'", name="code_is_simulated"),
        CheckConstraint(
            "status IN ('operating', 'standby', 'maintenance', 'dry_dock', 'inactive')",
            name="status_valid",
        ),
        CheckConstraint("deadweight_t > 0", name="deadweight_positive"),
        CheckConstraint("deck_area_m2 IS NULL OR deck_area_m2 > 0", name="deck_area_positive"),
        CheckConstraint("fuel_capacity_m3 > 0", name="fuel_capacity_positive"),
        CheckConstraint("crew_capacity > 0", name="crew_capacity_positive"),
        CheckConstraint("build_year BETWEEN 1980 AND 2030", name="build_year_range"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    vessel_type_id: Mapped[int] = mapped_column(
        ForeignKey("vessel_types.id", ondelete="RESTRICT"), index=True
    )
    status: Mapped[str] = mapped_column(String(20), server_default="standby", index=True)
    deadweight_t: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    deck_area_m2: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    fuel_capacity_m3: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    crew_capacity: Mapped[int] = mapped_column(SmallInteger)
    build_year: Mapped[int] = mapped_column(SmallInteger)
    home_port: Mapped[str] = mapped_column(String(100))  # fictitious base name
    is_active: Mapped[bool] = mapped_column(Boolean, server_default="true")

    vessel_type: Mapped[VesselType] = relationship()
