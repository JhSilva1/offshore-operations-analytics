"""Fleet use cases: list, detail, create, update and export vessels. Every change is audited."""

import csv
import io
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.audit import changed_fields
from app.domain.fleet import is_active_for
from app.domain.listing import csv_safe
from app.modules.audit import service as audit
from app.modules.auth.models import User
from app.modules.auth.service import ClientInfo
from app.modules.fleet import repository
from app.modules.fleet.models import Vessel
from app.modules.fleet.schemas import (
    CurrentMission,
    VesselCreate,
    VesselDetail,
    VesselOut,
    VesselUpdate,
)

EXPORT_COLUMNS = (
    "code", "name", "vessel_type", "status", "is_active", "deadweight_t", "deck_area_m2",
    "fuel_capacity_m3", "crew_capacity", "build_year", "home_port",
)  # fmt: skip
EXPORT_LIMIT = 10_000


class VesselNotFoundError(Exception):
    pass


class VesselConflictError(Exception):
    pass


class VesselValidationError(Exception):
    pass


def to_out(vessel: Vessel) -> VesselOut:
    return VesselOut(
        code=vessel.code,
        name=vessel.name,
        vessel_type=vessel.vessel_type.code,
        status=vessel.status,
        is_active=vessel.is_active,
        deadweight_t=vessel.deadweight_t,
        deck_area_m2=vessel.deck_area_m2,
        fuel_capacity_m3=vessel.fuel_capacity_m3,
        crew_capacity=vessel.crew_capacity,
        build_year=vessel.build_year,
        home_port=vessel.home_port,
        updated_at=vessel.updated_at,
    )


def _snapshot(vessel: Vessel) -> dict[str, Any]:
    return {**to_out(vessel).model_dump(exclude={"updated_at"})}


def list_vessels(session: Session, filters: dict[str, Any], offset: int, limit: int | None):
    vessels, total = repository.list_vessels(session, offset=offset, limit=limit, **filters)
    return [to_out(vessel) for vessel in vessels], total


def get_detail(session: Session, code: str) -> VesselDetail:
    vessel = repository.get_by_code(session, code)
    if vessel is None:
        raise VesselNotFoundError(f"Vessel {code} not found")
    mission = repository.current_mission(session, vessel.id)
    return VesselDetail(
        **to_out(vessel).model_dump(),
        vessel_type_name=vessel.vessel_type.name,
        equipment_count=repository.equipment_count(session, vessel.id),
        open_maintenance_orders=repository.open_order_count(session, vessel.id),
        current_mission=(
            CurrentMission(
                code=mission[0].code,
                mission_type=mission[1],
                started_at=mission[0].actual_start,
                planned_end=mission[0].planned_end,
            )
            if mission
            else None
        ),
    )


def _commit(session: Session) -> None:
    """Commit; a unique-key clash that slipped past the checks (two requests at once) is a 409."""
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        raise VesselConflictError("A vessel with this code or name already exists") from error


def create_vessel(
    session: Session, actor: User, data: VesselCreate, client: ClientInfo
) -> VesselDetail:
    if repository.get_by_code(session, data.code) is not None:
        raise VesselConflictError(f"Vessel {data.code} already exists")
    if repository.get_by_name(session, data.name) is not None:
        raise VesselConflictError(f"A vessel named {data.name} already exists")
    vessel_type = repository.get_type(session, data.vessel_type)
    if vessel_type is None:  # the schema allows only known codes; this guards a stale list
        raise VesselValidationError(f"Unknown vessel type {data.vessel_type}")
    fields = data.model_dump(exclude={"vessel_type"})
    vessel = repository.add(
        session,
        Vessel(**fields, vessel_type_id=vessel_type.id, is_active=is_active_for(data.status)),
    )
    session.refresh(vessel)
    audit.record(
        session,
        "CREATE",
        user_id=actor.id,
        entity_type="vessel",
        entity_id=vessel.id,
        ip_address=client.ip_address,
        user_agent=client.user_agent,
        changes=changed_fields({}, _snapshot(vessel)),
    )
    _commit(session)
    return get_detail(session, vessel.code)


def update_vessel(
    session: Session, actor: User, code: str, data: VesselUpdate, client: ClientInfo
) -> VesselDetail:
    vessel = repository.get_by_code(session, code)
    if vessel is None:
        raise VesselNotFoundError(f"Vessel {code} not found")
    before = _snapshot(vessel)
    changes = data.model_dump(exclude_unset=True)
    for field, value in changes.items():
        if value is None and field != "deck_area_m2":
            raise VesselValidationError(f"{field} cannot be empty")
    if "name" in changes and changes["name"].lower() != vessel.name.lower():
        if repository.get_by_name(session, changes["name"]) is not None:
            raise VesselConflictError(f"A vessel named {changes['name']} already exists")
    if "vessel_type" in changes:
        vessel_type = repository.get_type(session, changes.pop("vessel_type"))
        if vessel_type is None:
            raise VesselValidationError("Unknown vessel type")
        vessel.vessel_type = vessel_type
    for field, value in changes.items():
        setattr(vessel, field, value)
    vessel.is_active = is_active_for(vessel.status)
    session.flush()
    session.refresh(vessel)
    diff = changed_fields(before, _snapshot(vessel))
    if diff:
        audit.record(
            session,
            "UPDATE",
            user_id=actor.id,
            entity_type="vessel",
            entity_id=vessel.id,
            ip_address=client.ip_address,
            user_agent=client.user_agent,
            changes=diff,
        )
    _commit(session)
    return get_detail(session, vessel.code)


def export_csv(
    session: Session, actor: User, filters: dict[str, Any], client: ClientInfo
) -> tuple[str, int]:
    """The filtered list as CSV text (at most EXPORT_LIMIT rows), and the row count. Audited."""
    vessels, _ = repository.list_vessels(session, offset=0, limit=EXPORT_LIMIT, **filters)
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(EXPORT_COLUMNS)
    for vessel in vessels:
        row = to_out(vessel).model_dump()
        writer.writerow([csv_safe(row[column]) for column in EXPORT_COLUMNS])
    audit.record(
        session,
        "EXPORT",
        user_id=actor.id,
        entity_type="vessel",
        ip_address=client.ip_address,
        user_agent=client.user_agent,
        changes={
            "filters": {k: v for k, v in filters.items() if v is not None},
            "rows": len(vessels),
        },
    )
    session.commit()
    return buffer.getvalue(), len(vessels)
