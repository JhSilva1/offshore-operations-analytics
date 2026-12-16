"""Writes to the audit trail. Other modules call this service, never the table directly."""

import ipaddress
from typing import Any

from sqlalchemy.orm import Session

from app.modules.audit.models import AuditLog


def _valid_ip(value: str | None) -> str | None:
    """The column is INET; anything that is not an IP address (e.g. a test client) is dropped."""
    if not value:
        return None
    try:
        return str(ipaddress.ip_address(value))
    except ValueError:
        return None


def record(
    session: Session,
    action: str,
    *,
    user_id: int | None = None,
    entity_type: str | None = None,
    entity_id: int | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
    changes: dict[str, Any] | None = None,
) -> None:
    """Add one audit row to the session. The caller commits, together with its own changes."""
    session.add(
        AuditLog(
            action=action,
            user_id=user_id,
            entity_type=entity_type,
            entity_id=entity_id,
            ip_address=_valid_ip(ip_address),
            user_agent=(user_agent or "")[:255] or None,
            changes=changes,
        )
    )
