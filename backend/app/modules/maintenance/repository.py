"""Database access for maintenance orders."""

from datetime import date
from typing import Any

from sqlalchemy import Select, func, select, text
from sqlalchemy.orm import Session, joinedload

from app.domain.listing import like_pattern
from app.domain.maintenance import OPEN_STATUSES
from app.modules.equipment.models import Equipment
from app.modules.fleet.models import Vessel
from app.modules.maintenance.models import MaintenanceOrder, MaintenanceType

SORT_COLUMNS = {
    "code": MaintenanceOrder.code,
    "opened_at": MaintenanceOrder.opened_at,
    "due_date": MaintenanceOrder.due_date,
    "priority": MaintenanceOrder.priority,
    "status": MaintenanceOrder.status,
    "completed_at": MaintenanceOrder.completed_at,
}


def _filtered(filters: dict[str, Any], today: date) -> Select:
    statement = (
        select(MaintenanceOrder)
        .join(MaintenanceOrder.equipment)
        .join(Equipment.vessel)
        .join(MaintenanceOrder.maintenance_type)
    )
    if filters.get("vessel_code"):
        statement = statement.where(Vessel.code == filters["vessel_code"])
    if filters.get("equipment_code"):
        statement = statement.where(Equipment.code == filters["equipment_code"])
    if filters.get("maintenance_type"):
        statement = statement.where(MaintenanceType.code == filters["maintenance_type"])
    if filters.get("status"):
        statement = statement.where(MaintenanceOrder.status == filters["status"])
    if filters.get("priority"):
        statement = statement.where(MaintenanceOrder.priority == filters["priority"])
    if filters.get("overdue") is True:
        statement = statement.where(
            MaintenanceOrder.status.in_(OPEN_STATUSES), MaintenanceOrder.due_date < today
        )
    if filters.get("opened_from"):
        statement = statement.where(MaintenanceOrder.opened_at >= filters["opened_from"])
    if filters.get("opened_to"):
        statement = statement.where(MaintenanceOrder.opened_at < filters["opened_to"])
    if filters.get("search"):
        pattern = like_pattern(filters["search"])
        statement = statement.where(
            MaintenanceOrder.code.ilike(pattern, escape="\\")
            | MaintenanceOrder.title.ilike(pattern, escape="\\")
        )
    return statement


def list_orders(
    session: Session,
    filters: dict[str, Any],
    today: date,
    sort: str,
    descending: bool,
    offset: int,
    limit: int,
) -> tuple[list[MaintenanceOrder], int]:
    filtered = _filtered(filters, today)
    total = session.scalar(select(func.count()).select_from(filtered.subquery()))
    column = SORT_COLUMNS[sort]
    order = column.desc().nulls_last() if descending else column.asc().nulls_last()
    statement = (
        filtered.options(
            joinedload(MaintenanceOrder.equipment).joinedload(Equipment.vessel),
            joinedload(MaintenanceOrder.maintenance_type),
        )
        .order_by(order, MaintenanceOrder.code)
        .offset(offset)
        .limit(limit)
    )
    return list(session.scalars(statement)), total


def get_by_code(session: Session, code: str) -> MaintenanceOrder | None:
    statement = (
        select(MaintenanceOrder)
        .where(MaintenanceOrder.code == code)
        .options(
            joinedload(MaintenanceOrder.equipment).joinedload(Equipment.vessel),
            joinedload(MaintenanceOrder.maintenance_type),
        )
    )
    return session.scalars(statement).one_or_none()


def get_equipment(session: Session, code: str) -> Equipment | None:
    return session.scalars(select(Equipment).where(Equipment.code == code)).one_or_none()


def get_type(session: Session, code: str) -> MaintenanceType | None:
    return session.scalars(
        select(MaintenanceType).where(MaintenanceType.code == code)
    ).one_or_none()


def next_app_code(session: Session) -> str:
    """SIM-MO-A00001, A00002 ... from the sequence of migration 0005 (never reused)."""
    number = session.scalar(text("SELECT nextval('maintenance_order_app_code_seq')"))
    return f"SIM-MO-A{number:05d}"


def add(session: Session, order: MaintenanceOrder) -> MaintenanceOrder:
    session.add(order)
    session.flush()
    return order
