"""Reads the audit trail for the audit page (permission audit:read). Writes go through
service.record only."""

from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.core.csv_export import EXPORT_LIMIT, to_csv
from app.domain.listing import like_pattern
from app.modules.audit import service as audit
from app.modules.audit.models import AUDIT_ACTIONS, AuditLog
from app.modules.audit.schemas import AuditEntry, AuditFacets
from app.modules.auth.models import User
from app.modules.auth.service import ClientInfo
from app.modules.fleet.models import Vessel
from app.modules.maintenance.models import MaintenanceOrder

SORT_COLUMNS = {"occurred_at": AuditLog.occurred_at, "action": AuditLog.action}
EXPORT_COLUMNS = (
    "id", "occurred_at", "action", "user_email", "entity_type", "entity_id", "entity_label",
    "ip_address", "changes",
)  # fmt: skip

# entity_type -> (model, the column people know it by)
LABELS = {
    "vessel": (Vessel, Vessel.code),
    "maintenance_order": (MaintenanceOrder, MaintenanceOrder.code),
    "user": (User, User.email),
}


def _filtered(filters: dict[str, Any]) -> Select:
    statement = select(AuditLog, User.email, User.full_name).outerjoin(
        User, User.id == AuditLog.user_id
    )
    if filters.get("action"):
        statement = statement.where(AuditLog.action == filters["action"])
    if filters.get("entity_type"):
        statement = statement.where(AuditLog.entity_type == filters["entity_type"])
    if filters.get("entity_id") is not None:
        statement = statement.where(AuditLog.entity_id == filters["entity_id"])
    if filters.get("user"):
        pattern = like_pattern(filters["user"])
        statement = statement.where(
            User.email.ilike(pattern, escape="\\") | User.full_name.ilike(pattern, escape="\\")
        )
    if filters.get("start"):
        statement = statement.where(AuditLog.occurred_at >= filters["start"])
    if filters.get("end"):
        statement = statement.where(AuditLog.occurred_at < filters["end"])
    return statement


def _labels(session: Session, logs: list[AuditLog]) -> dict[tuple[str, int], str]:
    wanted: dict[str, set[int]] = {}
    for log in logs:
        if log.entity_type in LABELS and log.entity_id is not None:
            wanted.setdefault(log.entity_type, set()).add(log.entity_id)
    labels: dict[tuple[str, int], str] = {}
    for entity_type, ids in wanted.items():
        model, column = LABELS[entity_type]
        for entity_id, label in session.execute(select(model.id, column).where(model.id.in_(ids))):
            labels[(entity_type, entity_id)] = label
    return labels


def _entries(session: Session, rows) -> list[AuditEntry]:
    logs = [row.AuditLog for row in rows]
    labels = _labels(session, logs)
    entries = []
    for row in rows:
        log: AuditLog = row.AuditLog
        label = labels.get((log.entity_type, log.entity_id)) if log.entity_id else None
        if label is None and log.entity_type == "alert" and log.entity_id is not None:
            label = f"Alert #{log.entity_id}"
        entries.append(
            AuditEntry(
                id=log.id,
                occurred_at=log.occurred_at,
                action=log.action,
                user_email=row.email,
                user_name=row.full_name,
                entity_type=log.entity_type,
                entity_id=log.entity_id,
                entity_label=label,
                ip_address=str(log.ip_address) if log.ip_address else None,
                user_agent=log.user_agent,
                changes=log.changes,
            )
        )
    return entries


def _rows(session, filters, sort, descending, offset, limit):
    filtered = _filtered(filters)
    column = SORT_COLUMNS[sort]
    order = column.desc() if descending else column.asc()
    statement = filtered.order_by(order, AuditLog.id.desc()).offset(offset).limit(limit)
    return session.execute(statement).all(), filtered


def list_entries(session: Session, filters, sort, descending, offset, limit):
    rows, filtered = _rows(session, filters, sort, descending, offset, limit)
    total = session.scalar(select(func.count()).select_from(filtered.subquery()))
    return _entries(session, rows), total


def facets(session: Session) -> AuditFacets:
    types = session.scalars(
        select(AuditLog.entity_type)
        .where(AuditLog.entity_type.is_not(None))
        .distinct()
        .order_by(AuditLog.entity_type)
    )
    return AuditFacets(actions=list(AUDIT_ACTIONS), entity_types=list(types))


def export_csv(session: Session, actor: User, filters, sort, descending, client: ClientInfo):
    rows, _ = _rows(session, filters, sort, descending, 0, EXPORT_LIMIT)
    entries = _entries(session, rows)
    content = to_csv(EXPORT_COLUMNS, (entry.model_dump() for entry in entries))
    audit.record(
        session,
        "EXPORT",
        user_id=actor.id,
        entity_type="audit_log",
        ip_address=client.ip_address,
        user_agent=client.user_agent,
        changes={
            "filters": {k: str(v) for k, v in filters.items() if v is not None},
            "rows": len(entries),
        },
    )
    session.commit()
    return content, len(entries)


def utc_day(value: date | None) -> datetime | None:
    return datetime(value.year, value.month, value.day, tzinfo=UTC) if value else None
