"""Mission endpoints: missions:read to list and view, reports:export for CSV. Read only
(decision D21): missions come from the pipeline, and the API has no write endpoint."""

from datetime import UTC, date, datetime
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
from app.modules.missions import service
from app.modules.missions.repository import SORT_COLUMNS
from app.modules.missions.schemas import (
    MissionDetail,
    MissionOut,
    MissionStatus,
    MissionTypeCode,
    Performance,
    Timeline,
)

router = APIRouter(prefix="/missions", tags=["missions"])

Db = Annotated[Session, Depends(get_db)]
Reader = Annotated[User, require_permission("missions:read")]
DENIED = {401: {"description": "Not signed in"}, 403: {"description": "Missing permission"}}
NOT_FOUND = {404: {"description": "Mission or vessel not found"}}
INVALID = {422: {"description": "Invalid input"}}
VesselCode = Annotated[str | None, Query(max_length=20, examples=["SIM-PSV-03"])]


class MissionFilters:
    """Query parameters shared by the list and the CSV export."""

    def __init__(
        self,
        vessel_code: VesselCode = None,
        mission_type: MissionTypeCode | None = None,
        status_: Annotated[MissionStatus | None, Query(alias="status")] = None,
        start_from: Annotated[
            date | None, Query(description="Planned start on or after (UTC)")
        ] = None,
        start_to: Annotated[
            date | None, Query(description="Planned start before (UTC, exclusive)")
        ] = None,
        search: Annotated[
            str | None, Query(max_length=100, description="Text in the code, origin or destination")
        ] = None,
        sort: Annotated[
            str | None,
            Query(description=f"One of {', '.join(SORT_COLUMNS)}; prefix - for descending"),
        ] = None,
    ) -> None:
        try:
            self.sort, self.descending = parse_sort(sort, tuple(SORT_COLUMNS), "-planned_start")
        except SortError as error:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from None
        self.values = {
            "vessel_code": vessel_code,
            "mission_type": mission_type,
            "status": status_,
            "start_from": _utc(start_from),
            "start_to": _utc(start_to),
            "search": search,
        }


def _utc(day: date | None) -> datetime | None:
    return datetime(day.year, day.month, day.day, tzinfo=UTC) if day else None


Filters = Annotated[MissionFilters, Depends()]


@router.get("", response_model=Page[MissionOut], responses=DENIED)
def list_missions(user: Reader, db: Db, paging: Paging, filters: Filters) -> Page[MissionOut]:
    """Missions, latest planned start first by default. Costs are null without costs:read."""
    items, total = service.list_missions(
        db, user, filters.values, filters.sort, filters.descending, paging.offset, paging.page_size
    )
    return Page.of(items, total, paging)


@router.get(
    "/export.csv",
    response_class=Response,
    responses={**DENIED, 200: {"content": {"text/csv": {}}, "description": "CSV file"}},
)
def export_missions(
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
    return csv_response(content, "missions.csv")


@router.get(
    "/performance", response_model=Performance, responses={**DENIED, **NOT_FOUND, **INVALID}
)
def performance(
    user: Reader,
    db: Db,
    start: Annotated[
        date | None, Query(description="Inclusive. Default: 12 months before end")
    ] = None,
    end: Annotated[
        date | None, Query(description="Exclusive. Default: 1st of the current month")
    ] = None,
    vessel_code: VesselCode = None,
) -> Performance:
    """On-time rate, delay and cost variance of the missions completed in the period, for the
    fleet and per mission type (docs/kpi-catalog.md#mission-performance)."""
    try:
        period = resolve_period(start, end, datetime.now(UTC).date())
        return service.performance(db, user, *period, vessel_code)
    except PeriodError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from None
    except service.VesselNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None


@router.get("/timeline", response_model=Timeline, responses={**DENIED, **NOT_FOUND, **INVALID})
def timeline(
    _: Reader,
    db: Db,
    start: Annotated[date | None, Query(description="Inclusive. Default: 14 days ago")] = None,
    end: Annotated[
        date | None, Query(description="Exclusive. Default: 42 days after start (max 92)")
    ] = None,
    vessel_code: VesselCode = None,
    mission_type: MissionTypeCode | None = None,
) -> Timeline:
    """One lane per active vessel with its missions in the window, for a Gantt chart."""
    try:
        return service.timeline(db, start, end, vessel_code, mission_type)
    except service.TimelineError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from None
    except service.VesselNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None


@router.get("/{code}", response_model=MissionDetail, responses={**DENIED, **NOT_FOUND})
def get_mission(code: str, user: Reader, db: Db) -> MissionDetail:
    try:
        return service.get_detail(db, user, code)
    except service.MissionNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None
