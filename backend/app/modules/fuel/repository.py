"""Database access for fuel records. Read-only in the MVP (decision D11)."""

from datetime import date
from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.modules.fleet.models import Vessel
from app.modules.fuel.models import FuelRecord
from app.modules.missions.models import Mission

SORT_COLUMNS = {
    "record_date": FuelRecord.record_date,
    "vessel_code": Vessel.code,
    "operating_mode": FuelRecord.operating_mode,
    "operating_hours": FuelRecord.operating_hours,
    "fuel_consumed_m3": FuelRecord.fuel_consumed_m3,
}


def vessel_exists(session: Session, code: str) -> bool:
    return session.scalar(select(Vessel.id).where(Vessel.code == code)) is not None


def _filtered(filters: dict[str, Any]) -> Select:
    statement = (
        select(
            Vessel.code.label("vessel_code"),
            FuelRecord.record_date,
            FuelRecord.operating_mode,
            FuelRecord.operating_hours,
            FuelRecord.fuel_type,
            FuelRecord.fuel_consumed_m3,
            FuelRecord.distance_nm,
            Mission.code.label("mission_code"),
            FuelRecord.fuel_price_usd_per_m3,
            FuelRecord.fuel_cost_usd,
        )
        .join(Vessel, Vessel.id == FuelRecord.vessel_id)
        .outerjoin(Mission, Mission.id == FuelRecord.mission_id)
    )
    if filters.get("vessel_code"):
        statement = statement.where(Vessel.code == filters["vessel_code"])
    if filters.get("operating_mode"):
        statement = statement.where(FuelRecord.operating_mode == filters["operating_mode"])
    start: date | None = filters.get("start")
    end: date | None = filters.get("end")
    if start:
        statement = statement.where(FuelRecord.record_date >= start)
    if end:
        statement = statement.where(FuelRecord.record_date < end)
    return statement


def list_records(
    session: Session, filters: dict[str, Any], sort: str, descending: bool, offset: int, limit: int
) -> tuple[list[dict[str, Any]], int]:
    filtered = _filtered(filters)
    total = session.scalar(select(func.count()).select_from(filtered.subquery()))
    column = SORT_COLUMNS[sort]
    order = column.desc() if descending else column.asc()
    statement = (
        filtered.order_by(order, FuelRecord.record_date, Vessel.code, FuelRecord.operating_mode)
        .offset(offset)
        .limit(limit)
    )
    return [dict(row) for row in session.execute(statement).mappings()], total
