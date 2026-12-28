"""Alerts raised by rules (docs/alerts.md): pipelines raise them, users acknowledge and
resolve them."""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import CreatedAtMixin


class Alert(CreatedAtMixin, Base):
    """An alert raised by a rule, from triggering to acknowledgement and resolution."""

    __tablename__ = "alerts"
    __table_args__ = (
        CheckConstraint("severity IN ('info', 'warning', 'critical')", name="severity_valid"),
        CheckConstraint(
            "rule_code IN ('EQUIPMENT_ANOMALY', 'MAINTENANCE_OVERDUE', 'BUDGET_OVERRUN', "
            "'EQUIPMENT_FAILED')",
            name="rule_code_valid",
        ),
        # One alert per occurrence of a condition: the alert command is idempotent.
        UniqueConstraint("rule_code", "dedup_key"),
        CheckConstraint(
            "resolved_at IS NULL OR resolved_at >= triggered_at", name="resolved_after_triggered"
        ),
        # Dashboards ask "which alerts are still open?" all the time.
        Index("ix_alerts_open_severity", "severity", postgresql_where=text("resolved_at IS NULL")),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    rule_code: Mapped[str] = mapped_column(String(50))  # e.g. MAINTENANCE_OVERDUE
    dedup_key: Mapped[str] = mapped_column(
        String(120)
    )  # the occurrence, e.g. MO-2026-0042@2026-11-30
    severity: Mapped[str] = mapped_column(String(10))
    vessel_id: Mapped[int | None] = mapped_column(
        ForeignKey("vessels.id", ondelete="RESTRICT"), index=True
    )
    equipment_id: Mapped[int | None] = mapped_column(
        ForeignKey("equipment.id", ondelete="RESTRICT"), index=True
    )
    title: Mapped[str] = mapped_column(String(200))
    message: Mapped[str] = mapped_column(Text)
    triggered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    acknowledged_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )  # NULL with resolved_at set: resolved by the rule itself
    context: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
