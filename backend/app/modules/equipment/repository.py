"""Database access for equipment and sensor readings (read-only)."""

from datetime import datetime

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, joinedload

from app.domain.listing import like_pattern
from app.modules.equipment.models import (
    Equipment,
    EquipmentAnomaly,
    EquipmentReading,
    EquipmentType,
)
from app.modules.fleet.models import Vessel
from app.modules.maintenance.models import MaintenanceOrder

SORT_COLUMNS = {
    "code": Equipment.code,
    "name": Equipment.name,
    "status": Equipment.status,
    "criticality": Equipment.criticality,
    "operating_hours": Equipment.operating_hours,
    "next_maintenance_due_at": Equipment.next_maintenance_due_at,
}
OPEN_ORDER = ("open", "scheduled", "in_progress")


def _filtered(filters: dict) -> Select:
    statement = select(Equipment).join(Equipment.vessel).join(Equipment.equipment_type)
    if filters.get("vessel_code"):
        statement = statement.where(Vessel.code == filters["vessel_code"])
    if filters.get("equipment_type"):
        statement = statement.where(EquipmentType.code == filters["equipment_type"])
    if filters.get("status"):
        statement = statement.where(Equipment.status == filters["status"])
    if filters.get("criticality"):
        statement = statement.where(Equipment.criticality == filters["criticality"])
    if filters.get("search"):
        pattern = like_pattern(filters["search"])
        statement = statement.where(
            Equipment.code.ilike(pattern, escape="\\") | Equipment.name.ilike(pattern, escape="\\")
        )
    return statement


def list_equipment(
    session: Session, filters: dict, sort: str, descending: bool, offset: int, limit: int
) -> tuple[list[Equipment], int]:
    filtered = _filtered(filters)
    total = session.scalar(select(func.count()).select_from(filtered.subquery()))
    column = SORT_COLUMNS[sort]
    order = column.desc().nulls_last() if descending else column.asc().nulls_last()
    statement = (
        filtered.options(joinedload(Equipment.vessel), joinedload(Equipment.equipment_type))
        .order_by(order, Equipment.code)
        .offset(offset)
        .limit(limit)
    )
    return list(session.scalars(statement)), total


def get_by_code(session: Session, code: str) -> Equipment | None:
    statement = (
        select(Equipment)
        .where(Equipment.code == code)
        .options(joinedload(Equipment.vessel), joinedload(Equipment.equipment_type))
    )
    return session.scalars(statement).one_or_none()


def latest_reading(session: Session, equipment_id: int) -> EquipmentReading | None:
    statement = (
        select(EquipmentReading)
        .where(EquipmentReading.equipment_id == equipment_id)
        .order_by(EquipmentReading.recorded_at.desc())
        .limit(1)
    )
    return session.scalars(statement).first()


def readings(
    session: Session, equipment_id: int, start: datetime, end: datetime, limit: int
) -> list[EquipmentReading]:
    """Oldest first, at most limit + 1 rows (the extra one tells the caller it was cut)."""
    statement = (
        select(EquipmentReading)
        .where(
            EquipmentReading.equipment_id == equipment_id,
            EquipmentReading.recorded_at >= start,
            EquipmentReading.recorded_at < end,
        )
        .order_by(EquipmentReading.recorded_at)
        .limit(limit + 1)
    )
    return list(session.scalars(statement))


def open_order_count(session: Session, equipment_id: int) -> int:
    statement = select(func.count()).where(
        MaintenanceOrder.equipment_id == equipment_id, MaintenanceOrder.status.in_(OPEN_ORDER)
    )
    return session.scalar(statement)


def anomalies(
    session: Session, equipment_id: int, start: datetime, end: datetime, limit: int
) -> list[EquipmentAnomaly]:
    """Flags in [start, end), oldest first, at most limit + 1 rows."""
    statement = (
        select(EquipmentAnomaly)
        .where(
            EquipmentAnomaly.equipment_id == equipment_id,
            EquipmentAnomaly.recorded_at >= start,
            EquipmentAnomaly.recorded_at < end,
        )
        .order_by(EquipmentAnomaly.recorded_at)
        .limit(limit + 1)
    )
    return list(session.scalars(statement))


def anomaly_count(session: Session, equipment_id: int, start: datetime, end: datetime) -> int:
    statement = select(func.count()).where(
        EquipmentAnomaly.equipment_id == equipment_id,
        EquipmentAnomaly.recorded_at >= start,
        EquipmentAnomaly.recorded_at < end,
    )
    return session.scalar(statement)
