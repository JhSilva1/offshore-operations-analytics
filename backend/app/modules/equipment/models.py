"""Equipment installed on vessels, their types and simulated sensor readings."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.mixins import CreatedAtMixin, TimestampMixin
from app.modules.fleet.models import Vessel


class EquipmentType(Base):
    """Category of equipment with its SIMULATED normal operating ranges.

    The ranges are invented for this project to drive the data generator and the
    out-of-range alerts. They are not manufacturer or industry parameters.
    """

    __tablename__ = "equipment_types"
    __table_args__ = (
        CheckConstraint("temperature_min_c < temperature_max_c", name="temperature_range_valid"),
        CheckConstraint("pressure_min_bar < pressure_max_bar", name="pressure_range_valid"),
        CheckConstraint("vibration_max_mm_s > 0", name="vibration_max_positive"),
        CheckConstraint("maintenance_interval_hours > 0", name="interval_positive"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    temperature_min_c: Mapped[Decimal] = mapped_column(Numeric(6, 2))
    temperature_max_c: Mapped[Decimal] = mapped_column(Numeric(6, 2))
    pressure_min_bar: Mapped[Decimal] = mapped_column(Numeric(7, 2))
    pressure_max_bar: Mapped[Decimal] = mapped_column(Numeric(7, 2))
    vibration_max_mm_s: Mapped[Decimal] = mapped_column(Numeric(6, 2))
    maintenance_interval_hours: Mapped[int] = mapped_column(Integer)


class Equipment(TimestampMixin, Base):
    """A piece of equipment installed on one vessel (engine, generator, pump, ...)."""

    __tablename__ = "equipment"
    __table_args__ = (
        CheckConstraint("code LIKE 'SIM-%'", name="code_is_simulated"),
        CheckConstraint(
            "criticality IN ('low', 'medium', 'high', 'critical')", name="criticality_valid"
        ),
        CheckConstraint(
            "status IN ('operational', 'degraded', 'failed', 'under_maintenance', "
            "'decommissioned')",
            name="status_valid",
        ),
        CheckConstraint("operating_hours >= 0", name="operating_hours_not_negative"),
        Index("ix_equipment_vessel_id_status", "vessel_id", "status"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    code: Mapped[str] = mapped_column(String(30), unique=True)
    vessel_id: Mapped[int] = mapped_column(ForeignKey("vessels.id", ondelete="RESTRICT"))
    equipment_type_id: Mapped[int] = mapped_column(
        ForeignKey("equipment_types.id", ondelete="RESTRICT"), index=True
    )
    name: Mapped[str] = mapped_column(String(100))
    manufacturer: Mapped[str] = mapped_column(String(100))  # fictitious brand
    installed_on: Mapped[date] = mapped_column(Date)
    operating_hours: Mapped[Decimal] = mapped_column(Numeric(10, 1), server_default="0")
    criticality: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(20), server_default="operational")
    last_maintenance_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    next_maintenance_due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    vessel: Mapped[Vessel] = relationship()
    equipment_type: Mapped[EquipmentType] = relationship()


class EquipmentReading(CreatedAtMixin, Base):
    """One simulated sensor snapshot. Rows are history: never updated, never deleted."""

    __tablename__ = "equipment_readings"
    __table_args__ = (
        UniqueConstraint("equipment_id", "recorded_at"),
        CheckConstraint("vibration_mm_s >= 0", name="vibration_not_negative"),
        CheckConstraint("operating_hours >= 0", name="operating_hours_not_negative"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    equipment_id: Mapped[int] = mapped_column(ForeignKey("equipment.id", ondelete="RESTRICT"))
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    temperature_c: Mapped[Decimal] = mapped_column(Numeric(6, 2))
    pressure_bar: Mapped[Decimal] = mapped_column(Numeric(7, 2))
    vibration_mm_s: Mapped[Decimal] = mapped_column(Numeric(6, 2))
    operating_hours: Mapped[Decimal] = mapped_column(Numeric(10, 1))
    # Ground truth set by the generator: lets phase 6 measure how many planted
    # anomalies the detection actually finds. Detection must never read this column.
    injected_anomaly: Mapped[bool] = mapped_column(Boolean, server_default="false")


class EquipmentAnomaly(CreatedAtMixin, Base):
    """A reading flagged by the statistical anomaly detection (pipelines, step 6.1).

    Written only by `python -m ooad_pipelines.anomalies`, which replaces all rows on each run.
    `kind` is spike (one sensor far from its recent baseline) or drift (the health index of
    temperature, pressure and vibration moving the way wear moves them). `sensor` is the one
    that moved most; `value` and `baseline` are in its unit; `score` is in spreads (robust
    standard deviations). A flag is a warning to look at the equipment, not a diagnosis.
    """

    __tablename__ = "equipment_anomalies"
    __table_args__ = (
        CheckConstraint("kind IN ('spike', 'drift')", name="kind_valid"),
        CheckConstraint("sensor IN ('temperature', 'pressure', 'vibration')", name="sensor_valid"),
        Index("ix_equipment_anomalies_equipment_id_recorded_at", "equipment_id", "recorded_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    reading_id: Mapped[int] = mapped_column(
        ForeignKey("equipment_readings.id", ondelete="CASCADE"), unique=True
    )
    equipment_id: Mapped[int] = mapped_column(ForeignKey("equipment.id", ondelete="RESTRICT"))
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    kind: Mapped[str] = mapped_column(String(10))
    sensor: Mapped[str] = mapped_column(String(20))
    value: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    baseline: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    score: Mapped[Decimal] = mapped_column(Numeric(7, 2))
    detector_version: Mapped[str] = mapped_column(String(20))
