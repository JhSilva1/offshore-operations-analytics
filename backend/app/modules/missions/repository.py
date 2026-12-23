"""Database access for missions."""

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.domain.listing import like_pattern
from app.modules.fleet.models import Vessel
from app.modules.fuel.models import FuelRecord
from app.modules.missions.models import Mission, MissionType

SORT_COLUMNS = {
    "code": Mission.code,
    "planned_start": Mission.planned_start,
    "planned_end": Mission.planned_end,
    "actual_end": Mission.actual_end,
    "status": Mission.status,
    "estimated_cost_usd": Mission.estimated_cost_usd,
}

_LOAD = (joinedload(Mission.vessel), joinedload(Mission.mission_type))


def _filtered(filters: dict[str, Any]) -> Select:
    statement = select(Mission).join(Mission.vessel).join(Mission.mission_type)
    if filters.get("vessel_code"):
        statement = statement.where(Vessel.code == filters["vessel_code"])
    if filters.get("mission_type"):
        statement = statement.where(MissionType.code == filters["mission_type"])
    if filters.get("status"):
        statement = statement.where(Mission.status == filters["status"])
    if filters.get("start_from"):
        statement = statement.where(Mission.planned_start >= filters["start_from"])
    if filters.get("start_to"):
        statement = statement.where(Mission.planned_start < filters["start_to"])
    if filters.get("search"):
        pattern = like_pattern(filters["search"])
        statement = statement.where(
            Mission.code.ilike(pattern, escape="\\")
            | Mission.origin.ilike(pattern, escape="\\")
            | Mission.destination.ilike(pattern, escape="\\")
        )
    return statement


def list_missions(
    session: Session,
    filters: dict[str, Any],
    sort: str,
    descending: bool,
    offset: int,
    limit: int,
) -> tuple[list[Mission], int]:
    filtered = _filtered(filters)
    total = session.scalar(select(func.count()).select_from(filtered.subquery()))
    column = SORT_COLUMNS[sort]
    order = column.desc().nulls_last() if descending else column.asc().nulls_last()
    statement = filtered.options(*_LOAD).order_by(order, Mission.code).offset(offset).limit(limit)
    return list(session.scalars(statement)), total


def get_by_code(session: Session, code: str) -> Mission | None:
    statement = select(Mission).where(Mission.code == code).options(*_LOAD)
    return session.scalars(statement).one_or_none()


def fuel_for(session: Session, mission_id: int) -> tuple[Decimal, int]:
    row = session.execute(
        select(
            func.coalesce(func.sum(FuelRecord.fuel_consumed_m3), 0), func.count(FuelRecord.id)
        ).where(FuelRecord.mission_id == mission_id)
    ).one()
    return Decimal(row[0]), row[1]


def status_counts(
    session: Session, start: datetime, end: datetime, vessel_code: str | None
) -> dict[str, int]:
    statement = (
        select(Mission.status, func.count())
        .join(Mission.vessel)
        .where(Mission.planned_start >= start, Mission.planned_start < end)
        .group_by(Mission.status)
    )
    if vessel_code:
        statement = statement.where(Vessel.code == vessel_code)
    counts = dict.fromkeys(("planned", "in_progress", "completed", "cancelled"), 0)
    counts.update({status: count for status, count in session.execute(statement)})
    return counts


def vessel_exists(session: Session, code: str) -> bool:
    return session.scalar(select(func.count()).where(Vessel.code == code)) > 0


def timeline(
    session: Session,
    start: datetime,
    end: datetime,
    vessel_code: str | None,
    mission_type: str | None,
) -> tuple[list[Vessel], list[Mission]]:
    """Active vessels (or the one asked) and their non-cancelled missions overlapping
    [start, end), using actual dates where they exist (the same range as the EXCLUDE rule)."""
    vessels = select(Vessel).where(Vessel.is_active.is_(True)).order_by(Vessel.code)
    if vessel_code:
        vessels = select(Vessel).where(Vessel.code == vessel_code)
    bar_start = func.coalesce(Mission.actual_start, Mission.planned_start)
    bar_end = func.coalesce(Mission.actual_end, Mission.planned_end)
    missions = (
        select(Mission)
        .join(Mission.vessel)
        .join(Mission.mission_type)
        .where(
            Mission.status != "cancelled",
            bar_start < end,
            # an in-progress mission past its planned end still runs today
            or_(bar_end > start, Mission.status == "in_progress"),
        )
        .options(*_LOAD)
        .order_by(bar_start)
    )
    if vessel_code:
        missions = missions.where(Vessel.code == vessel_code)
    if mission_type:
        missions = missions.where(MissionType.code == mission_type)
    return list(session.scalars(vessels)), list(session.scalars(missions))
