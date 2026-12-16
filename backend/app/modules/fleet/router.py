"""Fleet endpoints: vessels:read to list and view, vessels:write to create and edit,
reports:export to download the list as CSV. Nothing is deleted (decision D11)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.core.pagination import Page, Paging
from app.db.session import get_db
from app.domain.listing import SortError, parse_sort
from app.modules.auth.dependencies import require_permission
from app.modules.auth.models import User
from app.modules.auth.router import client_info
from app.modules.fleet import service
from app.modules.fleet.repository import SORT_COLUMNS
from app.modules.fleet.schemas import (
    Status,
    VesselCreate,
    VesselDetail,
    VesselOut,
    VesselTypeCode,
    VesselUpdate,
)

router = APIRouter(prefix="/vessels", tags=["fleet"])

Db = Annotated[Session, Depends(get_db)]
TypeFilter = Annotated[VesselTypeCode | None, Query(description="Only this vessel type")]
StatusFilter = Annotated[Status | None, Query(description="Only this status")]
Search = Annotated[
    str | None, Query(max_length=100, description="Text in the code or the name", examples=["PSV"])
]
Sort = Annotated[
    str | None,
    Query(
        description=f"One of {', '.join(SORT_COLUMNS)}; prefix - for descending",
        examples=["-build_year"],
    ),
]
DENIED = {401: {"description": "Not signed in"}, 403: {"description": "Missing permission"}}


def _filters(vessel_type, status_, search, sort) -> dict:
    try:
        field, descending = parse_sort(sort, tuple(SORT_COLUMNS), "code")
    except SortError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from None
    return {
        "vessel_type": vessel_type,
        "status": status_,
        "search": search,
        "sort": field,
        "descending": descending,
    }


def _http(error: Exception) -> HTTPException:
    codes = {
        service.VesselNotFoundError: status.HTTP_404_NOT_FOUND,
        service.VesselConflictError: status.HTTP_409_CONFLICT,
        service.VesselValidationError: status.HTTP_422_UNPROCESSABLE_CONTENT,
    }
    return HTTPException(codes[type(error)], str(error))


@router.get("", response_model=Page[VesselOut], responses=DENIED)
def list_vessels(
    _: Annotated[User, require_permission("vessels:read")],
    db: Db,
    paging: Paging,
    vessel_type: TypeFilter = None,
    status_: Annotated[Status | None, Query(alias="status", description="Only this status")] = None,
    search: Search = None,
    sort: Sort = None,
) -> Page[VesselOut]:
    filters = _filters(vessel_type, status_, search, sort)
    items, total = service.list_vessels(db, filters, paging.offset, paging.page_size)
    return Page.of(items, total, paging)


@router.get(
    "/export.csv",
    response_class=Response,
    responses={**DENIED, 200: {"content": {"text/csv": {}}, "description": "CSV file"}},
)
def export_vessels(
    request: Request,
    _: Annotated[User, require_permission("vessels:read")],
    actor: Annotated[User, require_permission("reports:export")],
    db: Db,
    vessel_type: TypeFilter = None,
    status_: Annotated[Status | None, Query(alias="status", description="Only this status")] = None,
    search: Search = None,
    sort: Sort = None,
) -> Response:
    """The filtered list as a CSV file (simulated data). The download is audited."""
    filters = _filters(vessel_type, status_, search, sort)
    content, _rows = service.export_csv(db, actor, filters, client_info(request))
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="vessels.csv"'},
    )


@router.get(
    "/{code}", response_model=VesselDetail, responses={**DENIED, 404: {"description": "Not found"}}
)
def get_vessel(
    code: str, _: Annotated[User, require_permission("vessels:read")], db: Db
) -> VesselDetail:
    try:
        return service.get_detail(db, code)
    except service.VesselNotFoundError as error:
        raise _http(error) from None


@router.post(
    "",
    response_model=VesselDetail,
    status_code=status.HTTP_201_CREATED,
    responses={**DENIED, 409: {"description": "Code or name already used"}},
)
def create_vessel(
    data: VesselCreate,
    request: Request,
    response: Response,
    actor: Annotated[User, require_permission("vessels:write")],
    db: Db,
) -> VesselDetail:
    """Add a vessel. The code must start with SIM- (all data is simulated). Audited."""
    try:
        created = service.create_vessel(db, actor, data, client_info(request))
    except (service.VesselConflictError, service.VesselValidationError) as error:
        raise _http(error) from None
    response.headers["Location"] = f"/api/v1/vessels/{created.code}"
    return created


@router.patch(
    "/{code}",
    response_model=VesselDetail,
    responses={
        **DENIED,
        404: {"description": "Not found"},
        409: {"description": "Name already used"},
    },
)
def update_vessel(
    code: str,
    data: VesselUpdate,
    request: Request,
    actor: Annotated[User, require_permission("vessels:write")],
    db: Db,
) -> VesselDetail:
    """Change any field except the code. Setting status to inactive takes the vessel out of
    service (is_active false); there is no delete. Audited with the changed fields."""
    try:
        return service.update_vessel(db, actor, code, data, client_info(request))
    except (
        service.VesselNotFoundError,
        service.VesselConflictError,
        service.VesselValidationError,
    ) as error:
        raise _http(error) from None
