"""Equipment endpoints (equipment:read; CSV also needs reports:export). Read-only in the MVP."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.core.csv_export import csv_response
from app.core.pagination import Page, Paging
from app.db.session import get_db
from app.domain.listing import SortError, parse_sort
from app.modules.auth.dependencies import require_permission
from app.modules.auth.models import User
from app.modules.auth.router import client_info
from app.modules.equipment import service
from app.modules.equipment.repository import SORT_COLUMNS
from app.modules.equipment.schemas import (
    AnomalySeries,
    Criticality,
    EquipmentDetail,
    EquipmentOut,
    EquipmentTypeCode,
    ReadingSeries,
    Status,
)

router = APIRouter(prefix="/equipment", tags=["equipment"])

Db = Annotated[Session, Depends(get_db)]
Reader = Annotated[User, require_permission("equipment:read")]
VesselCode = Annotated[
    str | None, Query(max_length=20, description="Only this vessel", examples=["SIM-PSV-03"])
]
TypeFilter = Annotated[EquipmentTypeCode | None, Query(description="Only this equipment type")]
StatusFilter = Annotated[Status | None, Query(alias="status", description="Only this status")]
CriticalityFilter = Annotated[Criticality | None, Query(description="Only this criticality")]
Search = Annotated[str | None, Query(max_length=100, description="Text in the code or the name")]
Sort = Annotated[
    str | None, Query(description=f"One of {', '.join(SORT_COLUMNS)}; prefix - for descending")
]
DENIED = {401: {"description": "Not signed in"}, 403: {"description": "Missing permission"}}
NOT_FOUND = {404: {"description": "Equipment not found"}}


def _filters(vessel_code, equipment_type, status_, criticality, search) -> dict:
    return {
        "vessel_code": vessel_code,
        "equipment_type": equipment_type,
        "status": status_,
        "criticality": criticality,
        "search": search,
    }


def _sort(sort: str | None) -> tuple[str, bool]:
    try:
        return parse_sort(sort, tuple(SORT_COLUMNS), "code")
    except SortError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from None


@router.get("", response_model=Page[EquipmentOut], responses=DENIED)
def list_equipment(
    _: Reader,
    db: Db,
    paging: Paging,
    vessel_code: VesselCode = None,
    equipment_type: TypeFilter = None,
    status_: StatusFilter = None,
    criticality: CriticalityFilter = None,
    search: Search = None,
    sort: Sort = None,
) -> Page[EquipmentOut]:
    field, descending = _sort(sort)
    filters = _filters(vessel_code, equipment_type, status_, criticality, search)
    items, total = service.list_equipment(
        db, filters, field, descending, paging.offset, paging.page_size
    )
    return Page.of(items, total, paging)


@router.get(
    "/export.csv",
    response_class=Response,
    responses={**DENIED, 200: {"content": {"text/csv": {}}, "description": "CSV file"}},
)
def export_equipment(
    request: Request,
    _: Reader,
    actor: Annotated[User, require_permission("reports:export")],
    db: Db,
    vessel_code: VesselCode = None,
    equipment_type: TypeFilter = None,
    status_: StatusFilter = None,
    criticality: CriticalityFilter = None,
    search: Search = None,
    sort: Sort = None,
) -> Response:
    """The filtered list as a CSV file (simulated data). The download is audited."""
    field, descending = _sort(sort)
    filters = _filters(vessel_code, equipment_type, status_, criticality, search)
    content, _rows = service.export_csv(db, actor, filters, field, descending, client_info(request))
    return csv_response(content, "equipment.csv")


@router.get("/{code}", response_model=EquipmentDetail, responses={**DENIED, **NOT_FOUND})
def get_equipment(code: str, _: Reader, db: Db) -> EquipmentDetail:
    """Detail, simulated normal ranges, latest reading with flags, and open orders."""
    try:
        return service.get_detail(db, code)
    except service.EquipmentNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None


@router.get(
    "/{code}/readings",
    response_model=ReadingSeries,
    responses={**DENIED, **NOT_FOUND, 422: {"description": "Invalid window"}},
)
def get_readings(
    code: str,
    _: Reader,
    db: Db,
    start: Annotated[
        datetime | None,
        Query(description="Inclusive, with time zone", examples=["2026-11-01T00:00:00Z"]),
    ] = None,
    end: Annotated[
        datetime | None,
        Query(description="Exclusive, with time zone", examples=["2026-12-01T00:00:00Z"]),
    ] = None,
    limit: Annotated[int, Query(ge=1, le=5000, description="Most readings returned")] = 1000,
) -> ReadingSeries:
    """Sensor readings, oldest first. Without start and end: the 30 days up to the latest one."""
    try:
        return service.get_readings(db, code, start, end, limit)
    except service.EquipmentNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None
    except service.ReadingWindowError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from None


@router.get(
    "/{code}/anomalies",
    response_model=AnomalySeries,
    responses={**DENIED, **NOT_FOUND, 422: {"description": "Invalid window"}},
)
def get_anomalies(
    code: str,
    _: Reader,
    db: Db,
    start: Annotated[
        datetime | None,
        Query(description="Inclusive, with time zone", examples=["2026-11-01T00:00:00Z"]),
    ] = None,
    end: Annotated[
        datetime | None,
        Query(description="Exclusive, with time zone", examples=["2026-12-01T00:00:00Z"]),
    ] = None,
    limit: Annotated[int, Query(ge=1, le=5000, description="Most flags returned")] = 1000,
) -> AnomalySeries:
    """Readings flagged by the statistical anomaly detection, oldest first.

    Same window as the readings: without start and end, the 30 days up to the latest reading.
    A flag is a warning to look at the equipment, not a diagnosis. The data is simulated.
    """
    try:
        return service.get_anomalies(db, code, start, end, limit)
    except service.EquipmentNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None
    except service.ReadingWindowError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from None
