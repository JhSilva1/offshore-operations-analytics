"""Database access for HSE events."""

from datetime import datetime
from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.domain.listing import like_pattern
from app.modules.equipment.models import Equipment
from app.modules.fleet.models import Vessel
from app.modules.hse.models import HseEvent
from app.modules.missions.models import Mission

SORT_COLUMNS = {"occurred_at": HseEvent.occurred_at, "code": HseEvent.code}


def _filtered(filters: dict[str, Any]) -> Select:
    statement = (
        select(
            HseEvent,
            Vessel.code.label("vessel_code"),
            Mission.code.label("mission_code"),
            Equipment.code.label("equipment_code"),
        )
        .join(Vessel, Vessel.id == HseEvent.vessel_id)
        .outerjoin(Mission, Mission.id == HseEvent.mission_id)
        .outerjoin(Equipment, Equipment.id == HseEvent.equipment_id)
    )
    for name in ("event_type", "severity", "status"):
        if filters.get(name):
            statement = statement.where(getattr(HseEvent, name) == filters[name])
    if filters.get("vessel_code"):
        statement = statement.where(Vessel.code == filters["vessel_code"])
    if filters.get("start"):
        statement = statement.where(HseEvent.occurred_at >= filters["start"])
    if filters.get("end"):
        statement = statement.where(HseEvent.occurred_at < filters["end"])
    if filters.get("search"):
        pattern = like_pattern(filters["search"])
        statement = statement.where(
            HseEvent.title.ilike(pattern, escape="\\") | HseEvent.code.ilike(pattern, escape="\\")
        )
    return statement


def list_events(session: Session, filters, sort: str, descending: bool, offset: int, limit: int):
    filtered = _filtered(filters)
    total = session.scalar(select(func.count()).select_from(filtered.subquery()))
    column = SORT_COLUMNS[sort]
    order = column.desc() if descending else column.asc()
    rows = session.execute(
        filtered.order_by(order, HseEvent.code.desc()).offset(offset).limit(limit)
    )
    return rows.all(), total


def vessel_exists(session: Session, code: str) -> bool:
    return session.scalar(select(func.count()).where(Vessel.code == code)) > 0


def last_lost_time_injury(session: Session, now: datetime, vessel_code: str | None):
    statement = select(func.max(HseEvent.occurred_at)).where(
        HseEvent.event_type == "lost_time_injury", HseEvent.occurred_at <= now
    )
    if vessel_code:
        statement = statement.join(Vessel, Vessel.id == HseEvent.vessel_id).where(
            Vessel.code == vessel_code
        )
    return session.scalar(statement)


def open_investigations(session: Session, vessel_code: str | None) -> int:
    statement = select(func.count()).select_from(HseEvent).where(HseEvent.status == "open")
    if vessel_code:
        statement = statement.join(Vessel, Vessel.id == HseEvent.vessel_id).where(
            Vessel.code == vessel_code
        )
    return session.scalar(statement)
