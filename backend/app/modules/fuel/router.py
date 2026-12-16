"""Fuel endpoints: fuel:read to view, reports:export for CSV. Read-only in the MVP (D11).

Fuel and CO2 come from the KPI reference queries (docs/kpi-catalog.md). CO2 is an estimate
from fuel burned, not a reported emission.
"""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.core.csv_export import csv_response
from app.core.pagination import Page, Paging
from app.core.period import ReportPeriod, VesselCode
from app.db.session import get_db
from app.domain.fuel import OperatingMode
from app.domain.kpi import PeriodError
from app.domain.listing import SortError, parse_sort
from app.modules.auth.dependencies import require_permission
from app.modules.auth.models import User
from app.modules.auth.router import client_info
from app.modules.fuel import service
from app.modules.fuel.repository import SORT_COLUMNS
from app.modules.fuel.schemas import FuelDaily, FuelMonthly, FuelRecordOut, FuelSummary

router = APIRouter(prefix="/fuel", tags=["fuel"])

Db = Annotated[Session, Depends(get_db)]
Reader = Annotated[User, require_permission("fuel:read")]
ERRORS = {
    401: {"description": "Not signed in"},
    403: {"description": "Missing permission"},
    404: {"description": "Vessel not found"},
    422: {"description": "Invalid period or parameter"},
}


def _http(error: Exception) -> HTTPException:
    if isinstance(error, service.VesselNotFoundError):
        return HTTPException(status.HTTP_404_NOT_FOUND, str(error))
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error))


@router.get("/summary", response_model=FuelSummary, responses=ERRORS)
def summary(_: Reader, db: Db, period: ReportPeriod, vessel_code: VesselCode = None):
    """Fuel, hours at sea, fuel per hour and estimated CO2 for the period, plus fuel per
    operating mode (transit, dynamic positioning, standby, port)."""
    try:
        return service.summary(db, period, vessel_code)
    except service.VesselNotFoundError as error:
        raise _http(error) from None


@router.get("/daily", response_model=FuelDaily, responses=ERRORS)
def daily(_: Reader, db: Db, period: ReportPeriod, vessel_code: VesselCode = None):
    """One row per day with fuel records; at most 366 days."""
    try:
        return service.daily(db, period, vessel_code)
    except (service.VesselNotFoundError, PeriodError) as error:
        raise _http(error) from None


@router.get("/monthly", response_model=FuelMonthly, responses=ERRORS)
def monthly(_: Reader, db: Db, period: ReportPeriod, vessel_code: VesselCode = None):
    """One row per calendar month of the period (the first and last may be partial)."""
    try:
        return service.monthly(db, period, vessel_code)
    except service.VesselNotFoundError as error:
        raise _http(error) from None


class RecordFilters:
    """Query parameters shared by the record list and its CSV export."""

    def __init__(
        self,
        vessel_code: VesselCode = None,
        operating_mode: OperatingMode | None = None,
        start: Annotated[date | None, Query(description="Records on or after this day")] = None,
        end: Annotated[
            date | None, Query(description="Records before this day (exclusive)")
        ] = None,
        sort: Annotated[
            str | None,
            Query(description=f"One of {', '.join(SORT_COLUMNS)}; prefix - for descending"),
        ] = None,
    ) -> None:
        try:
            self.sort, self.descending = parse_sort(sort, tuple(SORT_COLUMNS), "-record_date")
        except SortError as error:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from None
        self.values = {
            "vessel_code": vessel_code,
            "operating_mode": operating_mode,
            "start": start,
            "end": end,
        }


Filters = Annotated[RecordFilters, Depends()]


@router.get("/records", response_model=Page[FuelRecordOut], responses=ERRORS)
def list_records(user: Reader, db: Db, paging: Paging, filters: Filters) -> Page[FuelRecordOut]:
    """Fuel records (one per vessel, day and operating mode), newest first by default.
    Price and cost are null for roles without costs:read."""
    items, total = service.list_records(
        db, user, filters.values, filters.sort, filters.descending, paging.offset, paging.page_size
    )
    return Page.of(items, total, paging)


@router.get(
    "/records/export.csv",
    response_class=Response,
    responses={**ERRORS, 200: {"content": {"text/csv": {}}, "description": "CSV file"}},
)
def export_records(
    request: Request,
    _: Reader,
    actor: Annotated[User, require_permission("reports:export")],
    db: Db,
    filters: Filters,
) -> Response:
    """The filtered records as a CSV file (simulated data, at most 10,000 rows). Audited."""
    content, _rows = service.export_csv(
        db, actor, filters.values, filters.sort, filters.descending, client_info(request)
    )
    return csv_response(content, "fuel_records.csv")
