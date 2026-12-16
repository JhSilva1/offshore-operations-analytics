"""Operating costs ledger and monthly budgets.

operational_costs is the single source for every cost total. A maintenance order or a
fuel record that generates a cost points to it here, so no cost is ever counted twice.
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import CHAR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.mixins import TimestampMixin


class CostCategory(Base):
    """Fuel, maintenance, crew, logistics, equipment, services, operations."""

    __tablename__ = "cost_categories"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(100))


class OperationalCost(Base):
    """Single ledger of operating costs; every cost total in the system is summed from here."""

    __tablename__ = "operational_costs"
    __table_args__ = (
        CheckConstraint("amount >= 0", name="amount_not_negative"),
        CheckConstraint("currency = 'USD'", name="currency_usd"),
        CheckConstraint("source IN ('generated', 'manual')", name="source_valid"),
        CheckConstraint(
            "maintenance_order_id IS NULL OR fuel_record_id IS NULL", name="single_origin"
        ),
        Index("ix_operational_costs_vessel_id_incurred_on", "vessel_id", "incurred_on"),
        Index(
            "ix_operational_costs_cost_category_id_incurred_on", "cost_category_id", "incurred_on"
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    vessel_id: Mapped[int | None] = mapped_column(ForeignKey("vessels.id", ondelete="RESTRICT"))
    cost_category_id: Mapped[int] = mapped_column(
        ForeignKey("cost_categories.id", ondelete="RESTRICT")
    )
    cost_center: Mapped[str] = mapped_column(String(20))  # e.g. CC-FLEET-01
    incurred_on: Mapped[date] = mapped_column(Date, index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    currency: Mapped[str] = mapped_column(CHAR(3), server_default="USD")
    description: Mapped[str | None] = mapped_column(String(255))
    maintenance_order_id: Mapped[int | None] = mapped_column(
        ForeignKey("maintenance_orders.id", ondelete="RESTRICT"), index=True
    )
    fuel_record_id: Mapped[int | None] = mapped_column(
        ForeignKey("fuel_records.id", ondelete="RESTRICT"), unique=True
    )
    source: Mapped[str] = mapped_column(String(20), server_default="manual")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    cost_category: Mapped[CostCategory] = relationship()


class CostBudget(TimestampMixin, Base):
    """Monthly budget per vessel and cost category. Base of the Budget Variance KPI."""

    __tablename__ = "cost_budgets"
    __table_args__ = (
        UniqueConstraint("vessel_id", "cost_category_id", "budget_month"),
        CheckConstraint("EXTRACT(DAY FROM budget_month) = 1", name="month_starts_on_day_1"),
        CheckConstraint("amount >= 0", name="amount_not_negative"),
        CheckConstraint("currency = 'USD'", name="currency_usd"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    vessel_id: Mapped[int] = mapped_column(ForeignKey("vessels.id", ondelete="RESTRICT"))
    cost_category_id: Mapped[int] = mapped_column(
        ForeignKey("cost_categories.id", ondelete="RESTRICT")
    )
    budget_month: Mapped[date] = mapped_column(Date)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    currency: Mapped[str] = mapped_column(CHAR(3), server_default="USD")
