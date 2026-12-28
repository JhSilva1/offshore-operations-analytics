"""Bodies of the audit trail endpoints (read only; the trail itself is append-only)."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

AuditAction = Literal[
    "LOGIN", "LOGIN_FAILED", "LOGOUT", "CREATE", "UPDATE", "DELETE", "EXPORT", "AI_QUERY"
]


class AuditEntry(BaseModel):
    id: int
    occurred_at: datetime
    action: AuditAction
    user_email: str | None = Field(description="null: no user (a failed sign-in) or removed")
    user_name: str | None
    entity_type: str | None
    entity_id: int | None
    entity_label: str | None = Field(
        description="A code people know (vessel or order code, user email), when there is one"
    )
    ip_address: str | None
    user_agent: str | None
    changes: dict[str, Any] | None = Field(description="Before and after values, or details")


class AuditFacets(BaseModel):
    actions: list[AuditAction]
    entity_types: list[str] = Field(description="Entity types present in the trail")
