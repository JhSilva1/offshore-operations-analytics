"""Database access for vessels.

The vessel detail also counts equipment, open orders and the current mission. Read-only joins
across modules are allowed in a repository; writes to another module's tables always go
through that module's service (ADR-0002).
"""

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, joinedload

from app.domain.listing import like_pattern
from app.modules.equipment.models import Equipment
from app.modules.fleet.models import Vessel, VesselType
from app.modules.maintenance.models import MaintenanceOrder
from app.modules.missions.models import Mission, MissionType

SORT_COLUMNS = {
    "code": Vessel.code,
    "name": Vessel.name,
    "status": Vessel.status,
    "build_year": Vessel.build_year,
    "deadweight_t": Vessel.deadweight_t,
    "updated_at": Vessel.updated_at,
}
OPEN_ORDER = ("open", "scheduled", "in_progress")


def _filtered(vessel_type: str | None, status: str | None, search: str | None) -> Select:
    statement = select(Vessel).join(Vessel.vessel_type)
    if vessel_type:
        statement = statement.where(VesselType.code == vessel_type)
    if status:
        statement = statement.where(Vessel.status == status)
    if search:
        pattern = like_pattern(search)
        statement = statement.where(
            Vessel.code.ilike(pattern, escape="\\") | Vessel.name.ilike(pattern, escape="\\")
        )
    return statement


def list_vessels(
    session: Session,
    *,
    vessel_type: str | None,
    status: str | None,
    search: str | None,
    sort: str,
    descending: bool,
    offset: int,
    limit: int | None,
) -> tuple[list[Vessel], int]:
    filtered = _filtered(vessel_type, status, search)
    total = session.scalar(select(func.count()).select_from(filtered.subquery()))
    column = SORT_COLUMNS[sort]
    order = column.desc() if descending else column.asc()
    statement = (
        filtered.options(joinedload(Vessel.vessel_type))
        .order_by(order, Vessel.code)  # code breaks ties, so pages never overlap
        .offset(offset)
    )
    if limit is not None:
        statement = statement.limit(limit)
    return list(session.scalars(statement)), total


def get_by_code(session: Session, code: str) -> Vessel | None:
    statement = select(Vessel).where(Vessel.code == code).options(joinedload(Vessel.vessel_type))
    return session.scalars(statement).one_or_none()


def get_by_name(session: Session, name: str) -> Vessel | None:
    return session.scalars(select(Vessel).where(func.lower(Vessel.name) == name.lower())).first()


def get_type(session: Session, code: str) -> VesselType | None:
    return session.scalars(select(VesselType).where(VesselType.code == code)).one_or_none()


def equipment_count(session: Session, vessel_id: int) -> int:
    return session.scalar(select(func.count()).where(Equipment.vessel_id == vessel_id))


def open_order_count(session: Session, vessel_id: int) -> int:
    statement = (
        select(func.count())
        .select_from(MaintenanceOrder)
        .join(Equipment, Equipment.id == MaintenanceOrder.equipment_id)
        .where(Equipment.vessel_id == vessel_id, MaintenanceOrder.status.in_(OPEN_ORDER))
    )
    return session.scalar(statement)


def current_mission(session: Session, vessel_id: int) -> tuple[Mission, str] | None:
    statement = (
        select(Mission, MissionType.code)
        .join(MissionType, MissionType.id == Mission.mission_type_id)
        .where(Mission.vessel_id == vessel_id, Mission.status == "in_progress")
        .order_by(Mission.actual_start.desc())
        .limit(1)
    )
    row = session.execute(statement).first()
    return (row[0], row[1]) if row else None


def add(session: Session, vessel: Vessel) -> Vessel:
    session.add(vessel)
    session.flush()
    return vessel
