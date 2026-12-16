"""Database access for the cost ledger. Read-only in the MVP (decision D11)."""

from datetime import date
from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.modules.costs.models import CostCategory, OperationalCost
from app.modules.fleet.models import Vessel
from app.modules.maintenance.models import MaintenanceOrder

SORT_COLUMNS = {
    "incurred_on": OperationalCost.incurred_on,
    "amount": OperationalCost.amount,
    "cost_center": OperationalCost.cost_center,
    "category_code": CostCategory.code,
}


def vessel_exists(session: Session, code: str) -> bool:
    return session.scalar(select(Vessel.id).where(Vessel.code == code)) is not None


def _filtered(filters: dict[str, Any]) -> Select:
    statement = (
        select(
            OperationalCost.incurred_on,
            Vessel.code.label("vessel_code"),
            CostCategory.code.label("category_code"),
            OperationalCost.cost_center,
            OperationalCost.amount,
            OperationalCost.currency,
            OperationalCost.description,
            OperationalCost.source,
            MaintenanceOrder.code.label("maintenance_order_code"),
            OperationalCost.fuel_record_id.is_not(None).label("from_fuel_record"),
        )
        .join(CostCategory, CostCategory.id == OperationalCost.cost_category_id)
        .outerjoin(Vessel, Vessel.id == OperationalCost.vessel_id)
        .outerjoin(MaintenanceOrder, MaintenanceOrder.id == OperationalCost.maintenance_order_id)
    )
    if filters.get("vessel_code"):
        statement = statement.where(Vessel.code == filters["vessel_code"])
    if filters.get("head_office") is True:
        statement = statement.where(OperationalCost.vessel_id.is_(None))
    if filters.get("head_office") is False:
        statement = statement.where(OperationalCost.vessel_id.is_not(None))
    if filters.get("category"):
        statement = statement.where(CostCategory.code == filters["category"])
    if filters.get("cost_center"):
        statement = statement.where(OperationalCost.cost_center == filters["cost_center"])
    if filters.get("source"):
        statement = statement.where(OperationalCost.source == filters["source"])
    start: date | None = filters.get("start")
    end: date | None = filters.get("end")
    if start:
        statement = statement.where(OperationalCost.incurred_on >= start)
    if end:
        statement = statement.where(OperationalCost.incurred_on < end)
    return statement


def list_lines(
    session: Session, filters: dict[str, Any], sort: str, descending: bool, offset: int, limit: int
) -> tuple[list[dict[str, Any]], int]:
    filtered = _filtered(filters)
    total = session.scalar(select(func.count()).select_from(filtered.subquery()))
    column = SORT_COLUMNS[sort]
    order = column.desc() if descending else column.asc()
    statement = filtered.order_by(order, OperationalCost.id).offset(offset).limit(limit)
    return [dict(row) for row in session.execute(statement).mappings()], total
