"""Health, safety and environment (HSE): simulated events and worked hours.

All values are simulated (docs/simulation-assumptions.md). Event rates are assumptions of the
generator, not industry statistics.
"""

from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import TimestampMixin

HSE_EVENT_TYPES = (
    "observation",
    "near_miss",
    "first_aid",
    "medical_treatment",
    "lost_time_injury",
    "property_damage",
    "environmental",
)


class HseEvent(TimestampMixin, Base):
    """One reported event on board a vessel.

    Types, from the least to the most serious for people:
    - observation: an unsafe act or condition someone reported before anything happened;
    - near_miss: something happened that could have hurt someone or caused damage, but did not;
    - first_aid / medical_treatment / lost_time_injury: an injury, by the care it needed;
      a lost-time injury kept the person away from work for at least one day (lost_days);
    - property_damage: damage to equipment or the vessel, nobody hurt;
    - environmental: a release to the sea or air (simulated, small).
    """

    __tablename__ = "hse_events"
    __table_args__ = (
        CheckConstraint(
            "event_type IN ('observation', 'near_miss', 'first_aid', 'medical_treatment', "
            "'lost_time_injury', 'property_damage', 'environmental')",
            name="event_type_valid",
        ),
        CheckConstraint("severity IN ('low', 'medium', 'high')", name="severity_valid"),
        CheckConstraint("status IN ('open', 'closed')", name="status_valid"),
        CheckConstraint(
            "(status = 'closed') = (closed_at IS NOT NULL)", name="closed_has_closed_at"
        ),
        CheckConstraint("closed_at IS NULL OR closed_at >= occurred_at", name="closed_after"),
        CheckConstraint(
            "(event_type = 'lost_time_injury') = (lost_days IS NOT NULL AND lost_days > 0)",
            name="lost_days_only_for_lti",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)  # SIM-HSE-00001
    vessel_id: Mapped[int] = mapped_column(
        ForeignKey("vessels.id", ondelete="RESTRICT"), index=True
    )
    mission_id: Mapped[int | None] = mapped_column(
        ForeignKey("missions.id", ondelete="SET NULL")
    )  # the mission the vessel was on, if any
    equipment_id: Mapped[int | None] = mapped_column(
        ForeignKey("equipment.id", ondelete="SET NULL")
    )  # the equipment involved, if any
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    event_type: Mapped[str] = mapped_column(String(30))
    severity: Mapped[str] = mapped_column(String(10))  # actual, or potential for near misses
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    lost_days: Mapped[int | None] = mapped_column(SmallInteger)  # lost-time injuries only
    status: Mapped[str] = mapped_column(String(10))  # investigation open or closed
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class HseWorkedHours(TimestampMixin, Base):
    """Hours worked on board, per vessel and month: the exposure that rates are divided by.

    Simulated as people on board each day x 12 hours (docs/simulation-assumptions.md).
    """

    __tablename__ = "hse_worked_hours"
    __table_args__ = (
        UniqueConstraint("vessel_id", "month"),
        CheckConstraint("EXTRACT(DAY FROM month) = 1", name="month_first_day"),
        CheckConstraint("person_days >= 0", name="person_days_not_negative"),
        CheckConstraint("worked_hours >= 0", name="worked_hours_not_negative"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    vessel_id: Mapped[int] = mapped_column(ForeignKey("vessels.id", ondelete="RESTRICT"))
    month: Mapped[date] = mapped_column(Date, index=True)
    person_days: Mapped[int] = mapped_column(Integer)
    worked_hours: Mapped[float] = mapped_column(Numeric(12, 1))
