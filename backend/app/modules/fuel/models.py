"""Fuel consumption per vessel, day and operating mode."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Computed,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.modules.fleet.models import Vessel


class FuelRecord(Base):
    """Grain: one vessel, one day, one operating mode.

    Operating modes:
    - transit: sailing between base and offshore units;
    - dp_operation: dynamic positioning, holding position next to a platform with thrusters
      (usually the highest consumption per hour);
    - standby: at sea, waiting, engines at low load;
    - port: alongside at the base.
    """

    __tablename__ = "fuel_records"
    __table_args__ = (
        UniqueConstraint("vessel_id", "record_date", "operating_mode"),
        CheckConstraint(
            "operating_mode IN ('transit', 'dp_operation', 'standby', 'port')",
            name="operating_mode_valid",
        ),
        CheckConstraint("operating_hours > 0 AND operating_hours <= 24", name="hours_in_day"),
        CheckConstraint("fuel_consumed_m3 >= 0", name="consumption_not_negative"),
        CheckConstraint("fuel_price_usd_per_m3 > 0", name="price_positive"),
        CheckConstraint("fuel_type IN ('MGO')", name="fuel_type_valid"),
        CheckConstraint("distance_nm IS NULL OR distance_nm >= 0", name="distance_not_negative"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    vessel_id: Mapped[int] = mapped_column(ForeignKey("vessels.id", ondelete="RESTRICT"))
    mission_id: Mapped[int | None] = mapped_column(
        ForeignKey("missions.id", ondelete="SET NULL"), index=True
    )
    record_date: Mapped[date] = mapped_column(Date, index=True)
    operating_mode: Mapped[str] = mapped_column(String(20))
    operating_hours: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    fuel_type: Mapped[str] = mapped_column(String(10), server_default="MGO")  # marine gas oil
    fuel_consumed_m3: Mapped[Decimal] = mapped_column(Numeric(10, 3))
    fuel_price_usd_per_m3: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    # Calculated by PostgreSQL on every insert/update; can never disagree with its inputs.
    fuel_cost_usd: Mapped[Decimal] = mapped_column(
        Numeric(14, 2),
        Computed("round(fuel_consumed_m3 * fuel_price_usd_per_m3, 2)", persisted=True),
    )
    distance_nm: Mapped[Decimal | None] = mapped_column(Numeric(8, 1))  # nautical miles
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    vessel: Mapped[Vessel] = relationship()
