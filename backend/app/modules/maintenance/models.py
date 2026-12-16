"""Maintenance orders (preventive, corrective, predictive, inspection)."""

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
    Numeric,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.mixins import TimestampMixin
from app.modules.equipment.models import Equipment

OPEN_STATUSES = ("open", "scheduled", "in_progress")


class MaintenanceType(Base):
    """Preventive, corrective, predictive or inspection."""

    __tablename__ = "maintenance_types"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    # Planned work (preventive, predictive, inspection) vs unplanned (corrective).
    # Drives the Unplanned Downtime KPI.
    is_planned: Mapped[bool] = mapped_column(Boolean)


class MaintenanceOrder(TimestampMixin, Base):
    """A unit of maintenance work on one piece of equipment, from opening to completion."""

    __tablename__ = "maintenance_orders"
    __table_args__ = (
        CheckConstraint("priority IN ('low', 'medium', 'high', 'critical')", name="priority_valid"),
        CheckConstraint(
            "status IN ('open', 'scheduled', 'in_progress', 'completed', 'cancelled')",
            name="status_valid",
        ),
        CheckConstraint("started_at IS NULL OR started_at >= opened_at", name="start_after_open"),
        CheckConstraint(
            "completed_at IS NULL OR (started_at IS NOT NULL AND completed_at >= started_at)",
            name="complete_after_start",
        ),
        CheckConstraint(
            "status <> 'completed' OR completed_at IS NOT NULL", name="completed_has_date"
        ),
        CheckConstraint("downtime_hours IS NULL OR downtime_hours >= 0", name="downtime_valid"),
        CheckConstraint("labor_cost >= 0 AND parts_cost >= 0", name="costs_not_negative"),
        Index("ix_maintenance_orders_equipment_id_status", "equipment_id", "status"),
        # Small index used by "overdue orders": only rows that are still open.
        Index(
            "ix_maintenance_orders_open_due_date",
            "due_date",
            postgresql_where=text("status IN ('open', 'scheduled', 'in_progress')"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    equipment_id: Mapped[int] = mapped_column(ForeignKey("equipment.id", ondelete="RESTRICT"))
    maintenance_type_id: Mapped[int] = mapped_column(
        ForeignKey("maintenance_types.id", ondelete="RESTRICT"), index=True
    )
    priority: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(20), server_default="open")
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    failure_mode: Mapped[str | None] = mapped_column(String(100))  # corrective orders only
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    due_date: Mapped[date | None] = mapped_column(Date)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    downtime_hours: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    labor_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), server_default="0")
    parts_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), server_default="0")
    created_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )

    equipment: Mapped[Equipment] = relationship()
    maintenance_type: Mapped[MaintenanceType] = relationship()
