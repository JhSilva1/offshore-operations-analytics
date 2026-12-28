"""HSE endpoints: permission hse:read (every role), reports:export for CSV. Read only."""

from datetime import UTC, date, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.core.csv_export import csv_response
from app.core.pagination import Page, Paging
from app.db.session import get_db
from app.domain.kpi import PeriodError, resolve_period
from app.domain.listing import SortError, parse_sort
from app.modules.auth.dependencies import require_permission
from app.modules.auth.models import User
from app.modules.auth.router import client_info
from app.modules.hse import service
from app.modules.hse.repository import SORT_COLUMNS
from app.modules.hse.schemas import EventStatus, EventType, HseEventOut, HseSummary, Severity

router = APIRouter(prefix="/hse", tags=["hse"])

Db = Annotated[Session, Depends(get_db)]
Reader = Annotated[User, require_permission("hse:read")]
DENIED = {401: {"description": "Not signed in"}, 403: {"description": "Missing permission"}}
VesselCode = Annotated[str | None, Query(max_length=20, examples=["SIM-RSV-01"])]


def _utc(day: date | None) -> datetime | None:
    return datetime(day.year, day.month, day.day, tzinfo=UTC) if day else None


class EventFilters:
    def __init__(
        self,
        event_type: EventType | None = None,
        severity: Severity | None = None,
        status_: Annotated[EventStatus | None, Query(alias="status")] = None,
        vessel_code: VesselCode = None,
        start: Annotated[date | None, Query(description="From this day (UTC)")] = None,
        end: Annotated[date | None, Query(description="Up to this day, included (UTC)")] = None,
        search: Annotated[
            str | None, Query(max_length=100, description="Text in the title or code")
        ] = None,
        sort: Annotated[
            str | None,
            Query(description=f"One of {', '.join(SORT_COLUMNS)}; prefix - for descending"),
        ] = None,
    ) -> None:
        if start and end and end < start:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "end is before start")
        try:
            self.sort, self.descending = parse_sort(sort, tuple(SORT_COLUMNS), "-occurred_at")
        except SortError as error:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from None
        self.values = {
            "event_type": event_type,
            "severity": severity,
            "status": status_,
            "vessel_code": vessel_code,
            "start": _utc(start),
            "end": _utc(end + timedelta(days=1)) if end else None,
            "search": search,
        }


Filters = Annotated[EventFilters, Depends()]


@router.get(
    "/summary",
    response_model=HseSummary,
    responses={
        **DENIED,
        404: {"description": "Vessel not found"},
        422: {"description": "Bad period"},
    },
)
def summary(
    _: Reader,
    db: Db,
    start: Annotated[
        date | None, Query(description="Inclusive. Default: 12 months before end")
    ] = None,
    end: Annotated[
        date | None, Query(description="Exclusive. Default: 1st of the current month")
    ] = None,
    vessel_code: VesselCode = None,
) -> HseSummary:
    """Rates per 200,000 hours worked, month by month and per vessel, plus days since the last
    lost-time injury and open investigations (docs/kpi-catalog.md#hse-rates). Simulated data."""
    try:
        period = resolve_period(start, end, datetime.now(UTC).date())
        return service.summary(db, *period, vessel_code)
    except PeriodError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from None
    except service.VesselNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None


@router.get("/events", response_model=Page[HseEventOut], responses=DENIED)
def list_events(_: Reader, db: Db, paging: Paging, filters: Filters) -> Page[HseEventOut]:
    """Reported events, latest first."""
    items, total = service.list_events(
        db, filters.values, filters.sort, filters.descending, paging.offset, paging.page_size
    )
    return Page.of(items, total, paging)


@router.get(
    "/events/export.csv",
    response_class=Response,
    responses={**DENIED, 200: {"content": {"text/csv": {}}, "description": "CSV file"}},
)
def export_events(
    request: Request,
    _: Reader,
    actor: Annotated[User, require_permission("reports:export")],
    db: Db,
    filters: Filters,
) -> Response:
    """The filtered events as a CSV file (simulated data). The download is audited."""
    content, _rows = service.export_csv(
        db, actor, filters.values, filters.sort, filters.descending, client_info(request)
    )
    return csv_response(content, "hse_events.csv")
