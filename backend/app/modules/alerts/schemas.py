"""Bodies of the alert endpoints. Budget alerts lose their figures for roles without
costs:read: the title keeps the vessel and the month, the message and amounts are hidden."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

RuleCode = Literal["EQUIPMENT_ANOMALY", "MAINTENANCE_OVERDUE", "BUDGET_OVERRUN", "EQUIPMENT_FAILED"]
Severity = Literal["info", "warning", "critical"]
AlertState = Literal["open", "acknowledged", "resolved"]


class AlertOut(BaseModel):
    id: int
    rule_code: RuleCode
    severity: Severity
    state: AlertState = Field(description="open: nobody has acknowledged it yet")
    title: str
    message: str
    vessel_code: str | None
    equipment_code: str | None
    order_code: str | None = Field(description="The overdue order, for MAINTENANCE_OVERDUE")
    triggered_at: datetime
    acknowledged_at: datetime | None
    acknowledged_by: str | None
    resolved_at: datetime | None
    resolved_by: str | None = Field(description='A person\'s name, or "rule" when the rule did')
    resolution_note: str | None
    context: dict[str, Any] = Field(description="What the rule measured (simulated data)")
    costs_restricted: bool


class AlertSummary(BaseModel):
    """Alerts not resolved yet, for the menu badge and the page header."""

    open: int = Field(description="Not acknowledged and not resolved")
    acknowledged: int = Field(description="Acknowledged, not resolved")
    by_severity: dict[Severity, int] = Field(description="Not resolved, by severity")


class ResolveBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    note: str | None = Field(default=None, max_length=500, description="What was done")
