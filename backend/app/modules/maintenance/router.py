"""Maintenance endpoints: maintenance:read to list and view, maintenance:write to open and
update orders (Administrator, Maintenance Analyst), reports:export for CSV. No delete:
an order ends as completed or cancelled."""

from datetime import UTC, date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.core.csv_export import csv_response
from app.core.pagination import Page, Paging
from app.db.session import get_db
from app.domain.kpi import PeriodError, resolve_period
from app.domain.listing import SortError, parse_sort
from app.domain.maintenance import OrderRuleError
from app.modules.auth.dependencies import require_permission
from app.modules.auth.models import User
from app.modules.auth.router import client_info
from app.modules.maintenance import service
from app.modules.maintenance.repository import SORT_COLUMNS
from app.modules.maintenance.schemas import (
    MaintenanceTypeCode,
    OrderCreate,
    OrderDetail,
    OrderOut,
    OrderStatus,
    OrderUpdate,
    Priority,
    Reliability,
)

router = APIRouter(prefix="/maintenance", tags=["maintenance"])

Db = Annotated[Session, Depends(get_db)]
Reader = Annotated[User, require_permission("maintenance:read")]
Writer = Annotated[User, require_permission("maintenance:write")]
DENIED = {401: {"description": "Not signed in"}, 403: {"description": "Missing permission"}}
NOT_FOUND = {404: {"description": "Order or equipment not found"}}
RULE = {422: {"description": "Invalid input or a workflow rule broken"}}


class OrderFilters:
    """Query parameters shared by the list and the CSV export."""

    def __init__(
        self,
        vessel_code: Annotated[str | None, Query(max_length=20, examples=["SIM-PSV-03"])] = None,
        equipment_code: Annotated[str | None, Query(max_length=30)] = None,
        maintenance_type: MaintenanceTypeCode | None = None,
        status_: Annotated[OrderStatus | None, Query(alias="status")] = None,
        priority: Priority | None = None,
        overdue: Annotated[
            bool | None, Query(description="true: still open after the due date")
        ] = None,
        opened_from: Annotated[date | None, Query(description="Opened on or after (UTC)")] = None,
        opened_to: Annotated[
            date | None, Query(description="Opened before (UTC, exclusive)")
        ] = None,
        search: Annotated[
            str | None, Query(max_length=100, description="Text in the code or title")
        ] = None,
        sort: Annotated[
            str | None,
            Query(description=f"One of {', '.join(SORT_COLUMNS)}; prefix - for descending"),
        ] = None,
    ) -> None:
        try:
            self.sort, self.descending = parse_sort(sort, tuple(SORT_COLUMNS), "-opened_at")
        except SortError as error:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from None
        self.values = {
            "vessel_code": vessel_code,
            "equipment_code": equipment_code,
            "maintenance_type": maintenance_type,
            "status": status_,
            "priority": priority,
            "overdue": overdue,
            "opened_from": _utc(opened_from),
            "opened_to": _utc(opened_to),
            "search": search,
        }


def _utc(day: date | None) -> datetime | None:
    return datetime(day.year, day.month, day.day, tzinfo=UTC) if day else None


Filters = Annotated[OrderFilters, Depends()]


def _http(error: Exception) -> HTTPException:
    if isinstance(error, service.OrderNotFoundError | service.EquipmentNotFoundError):
        return HTTPException(status.HTTP_404_NOT_FOUND, str(error))
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error))


@router.get("/orders", response_model=Page[OrderOut], responses=DENIED)
def list_orders(user: Reader, db: Db, paging: Paging, filters: Filters) -> Page[OrderOut]:
    """Orders, newest first by default. Costs are null for roles without costs:read."""
    items, total = service.list_orders(
        db, user, filters.values, filters.sort, filters.descending, paging.offset, paging.page_size
    )
    return Page.of(items, total, paging)


@router.get(
    "/orders/export.csv",
    response_class=Response,
    responses={**DENIED, 200: {"content": {"text/csv": {}}, "description": "CSV file"}},
)
def export_orders(
    request: Request,
    _: Reader,
    actor: Annotated[User, require_permission("reports:export")],
    db: Db,
    filters: Filters,
) -> Response:
    """The filtered list as a CSV file (simulated data). The download is audited."""
    content, _rows = service.export_csv(
        db, actor, filters.values, filters.sort, filters.descending, client_info(request)
    )
    return csv_response(content, "maintenance_orders.csv")


@router.get("/orders/{code}", response_model=OrderDetail, responses={**DENIED, **NOT_FOUND})
def get_order(code: str, user: Reader, db: Db) -> OrderDetail:
    try:
        return service.get_detail(db, user, code)
    except service.OrderNotFoundError as error:
        raise _http(error) from None


@router.post(
    "/orders",
    response_model=OrderDetail,
    status_code=status.HTTP_201_CREATED,
    responses={**DENIED, **NOT_FOUND, **RULE},
)
def create_order(
    data: OrderCreate, request: Request, response: Response, actor: Writer, db: Db
) -> OrderDetail:
    """Open an order (status open). The code is assigned: SIM-MO-A00001, A00002 ... Audited."""
    try:
        created = service.create_order(db, actor, data, client_info(request))
    except (service.EquipmentNotFoundError, OrderRuleError) as error:
        raise _http(error) from None
    response.headers["Location"] = f"/api/v1/maintenance/orders/{created.code}"
    return created


@router.patch(
    "/orders/{code}", response_model=OrderDetail, responses={**DENIED, **NOT_FOUND, **RULE}
)
def update_order(
    code: str, data: OrderUpdate, request: Request, actor: Writer, db: Db
) -> OrderDetail:
    """Change fields or move along the workflow: open -> scheduled -> in_progress -> completed,
    or cancelled. Starting records started_at; completing records completed_at and, unless
    sent, the downtime from start to completion. Completed and cancelled orders are final."""
    try:
        return service.update_order(db, actor, code, data, client_info(request))
    except (service.OrderNotFoundError, OrderRuleError) as error:
        raise _http(error) from None


@router.get("/reliability", response_model=Reliability, responses={**DENIED, **RULE})
def reliability(
    _: Reader,
    db: Db,
    start: Annotated[
        date | None, Query(description="Inclusive. Default: 12 months before end")
    ] = None,
    end: Annotated[
        date | None, Query(description="Exclusive. Default: 1st of the current month")
    ] = None,
    vessel_code: Annotated[str | None, Query(max_length=20)] = None,
    limit: Annotated[int, Query(ge=1, le=500, description="Equipment rows returned")] = 20,
) -> Reliability:
    """MTBF and MTTR for the fleet (or one vessel) and per equipment item, most failures first.
    Same definitions as the dashboard (docs/kpi-catalog.md)."""
    try:
        period = resolve_period(start, end, datetime.now(UTC).date())
    except PeriodError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from None
    return service.reliability(db, *period, vessel_code, limit)
