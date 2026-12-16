"""Cost endpoints: costs:read to view (Administrator, Operations Manager, Maintenance Analyst,
Data Analyst; not Viewer), reports:export for CSV. Read-only in the MVP (decision D11).

Totals and budget variance come from the KPI reference queries (docs/kpi-catalog.md).
"""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.core.csv_export import csv_response
from app.core.pagination import Page, Paging
from app.core.period import ReportPeriod, VesselCode
from app.db.session import get_db
from app.domain.listing import SortError, parse_sort
from app.modules.auth.dependencies import require_permission
from app.modules.auth.models import User
from app.modules.auth.router import client_info
from app.modules.costs import service
from app.modules.costs.repository import SORT_COLUMNS
from app.modules.costs.schemas import (
    CostCategoryCode,
    CostLineOut,
    CostMonthly,
    CostSource,
    CostSummary,
)

router = APIRouter(prefix="/costs", tags=["costs"])

Db = Annotated[Session, Depends(get_db)]
Reader = Annotated[User, require_permission("costs:read")]
ERRORS = {
    401: {"description": "Not signed in"},
    403: {"description": "Missing permission (costs:read; reports:export for CSV)"},
    404: {"description": "Vessel not found"},
    422: {"description": "Invalid period or parameter"},
}


def _not_found(error: Exception) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, str(error))


@router.get("/summary", response_model=CostSummary, responses=ERRORS)
def summary(_: Reader, db: Db, period: ReportPeriod, vessel_code: VesselCode = None):
    """Total operating cost of the period and its split by category, vessel and cost center.
    Each split adds up to the total."""
    try:
        return service.summary(db, period, vessel_code)
    except service.VesselNotFoundError as error:
        raise _not_found(error) from None


@router.get("/monthly", response_model=CostMonthly, responses=ERRORS)
def monthly(_: Reader, db: Db, period: ReportPeriod, vessel_code: VesselCode = None):
    """Month by month: total cost, cost tied to vessels against budget, and budget variance."""
    try:
        return service.monthly(db, period, vessel_code)
    except service.VesselNotFoundError as error:
        raise _not_found(error) from None


class LineFilters:
    """Query parameters shared by the ledger list and its CSV export."""

    def __init__(
        self,
        vessel_code: VesselCode = None,
        head_office: Annotated[
            bool | None, Query(description="true: only lines without a vessel; false: none")
        ] = None,
        category: CostCategoryCode | None = None,
        cost_center: Annotated[str | None, Query(max_length=20, examples=["CC-PSV"])] = None,
        source: CostSource | None = None,
        start: Annotated[date | None, Query(description="Incurred on or after this day")] = None,
        end: Annotated[
            date | None, Query(description="Incurred before this day (exclusive)")
        ] = None,
        sort: Annotated[
            str | None,
            Query(description=f"One of {', '.join(SORT_COLUMNS)}; prefix - for descending"),
        ] = None,
    ) -> None:
        try:
            self.sort, self.descending = parse_sort(sort, tuple(SORT_COLUMNS), "-incurred_on")
        except SortError as error:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from None
        self.values = {
            "vessel_code": vessel_code,
            "head_office": head_office,
            "category": category,
            "cost_center": cost_center,
            "source": source,
            "start": start,
            "end": end,
        }


Filters = Annotated[LineFilters, Depends()]


@router.get("/lines", response_model=Page[CostLineOut], responses=ERRORS)
def list_lines(_: Reader, db: Db, paging: Paging, filters: Filters) -> Page[CostLineOut]:
    """Lines of the cost ledger, newest first by default."""
    items, total = service.list_lines(
        db, filters.values, filters.sort, filters.descending, paging.offset, paging.page_size
    )
    return Page.of(items, total, paging)


@router.get(
    "/lines/export.csv",
    response_class=Response,
    responses={**ERRORS, 200: {"content": {"text/csv": {}}, "description": "CSV file"}},
)
def export_lines(
    request: Request,
    _: Reader,
    actor: Annotated[User, require_permission("reports:export")],
    db: Db,
    filters: Filters,
) -> Response:
    """The filtered ledger as a CSV file (simulated data, at most 10,000 rows). Audited."""
    content, _rows = service.export_csv(
        db, actor, filters.values, filters.sort, filters.descending, client_info(request)
    )
    return csv_response(content, "operating_costs.csv")
