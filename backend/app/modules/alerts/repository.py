"""Database access for alerts."""

from typing import Any

from sqlalchemy import Select, case, func, select
from sqlalchemy.orm import Session, aliased

from app.domain.listing import like_pattern
from app.modules.alerts.models import Alert
from app.modules.auth.models import User
from app.modules.equipment.models import Equipment
from app.modules.fleet.models import Vessel

SEVERITY_RANK = case({"critical": 3, "warning": 2, "info": 1}, value=Alert.severity, else_=0)
SORT_COLUMNS = {"triggered_at": Alert.triggered_at, "severity": SEVERITY_RANK}

Acknowledger = aliased(User)
Resolver = aliased(User)


def _base() -> Select:
    return (
        select(
            Alert,
            Vessel.code.label("vessel_code"),
            Equipment.code.label("equipment_code"),
            Acknowledger.full_name.label("acknowledged_by"),
            Resolver.full_name.label("resolved_by"),
        )
        .outerjoin(Vessel, Vessel.id == Alert.vessel_id)
        .outerjoin(Equipment, Equipment.id == Alert.equipment_id)
        .outerjoin(Acknowledger, Acknowledger.id == Alert.acknowledged_by_user_id)
        .outerjoin(Resolver, Resolver.id == Alert.resolved_by_user_id)
    )


def _filtered(filters: dict[str, Any]) -> Select:
    statement = _base()
    state = filters.get("state")
    if state == "open":
        statement = statement.where(Alert.resolved_at.is_(None), Alert.acknowledged_at.is_(None))
    elif state == "acknowledged":
        statement = statement.where(Alert.resolved_at.is_(None), Alert.acknowledged_at.is_not(None))
    elif state == "resolved":
        statement = statement.where(Alert.resolved_at.is_not(None))
    elif state == "unresolved":
        statement = statement.where(Alert.resolved_at.is_(None))
    if filters.get("severity"):
        statement = statement.where(Alert.severity == filters["severity"])
    if filters.get("rule_code"):
        statement = statement.where(Alert.rule_code == filters["rule_code"])
    if filters.get("vessel_code"):
        statement = statement.where(Vessel.code == filters["vessel_code"])
    if filters.get("search"):
        pattern = like_pattern(filters["search"])
        statement = statement.where(Alert.title.ilike(pattern, escape="\\"))
    return statement


def list_alerts(session: Session, filters, sort: str, descending: bool, offset: int, limit: int):
    filtered = _filtered(filters)
    total = session.scalar(select(func.count()).select_from(filtered.subquery()))
    column = SORT_COLUMNS[sort]
    first = column.desc() if descending else column.asc()
    # Ties: the most severe, then the latest first.
    statement = filtered.order_by(
        first, SEVERITY_RANK.desc(), Alert.triggered_at.desc(), Alert.id.desc()
    )
    return session.execute(statement.offset(offset).limit(limit)).all(), total


def get_row(session: Session, alert_id: int):
    return session.execute(_base().where(Alert.id == alert_id)).one_or_none()


def get_for_update(session: Session, alert_id: int) -> Alert | None:
    return session.scalars(select(Alert).where(Alert.id == alert_id).with_for_update()).first()


def summary(session: Session) -> dict[str, Any]:
    unresolved = Alert.resolved_at.is_(None)
    row = session.execute(
        select(
            func.count().filter(unresolved, Alert.acknowledged_at.is_(None)),
            func.count().filter(unresolved, Alert.acknowledged_at.is_not(None)),
        )
    ).one()
    by_severity = dict.fromkeys(("critical", "warning", "info"), 0)
    for severity, count in session.execute(
        select(Alert.severity, func.count()).where(unresolved).group_by(Alert.severity)
    ):
        by_severity[severity] = count
    return {"open": row[0], "acknowledged": row[1], "by_severity": by_severity}
