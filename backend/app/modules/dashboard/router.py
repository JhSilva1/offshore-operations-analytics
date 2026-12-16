"""Executive dashboard endpoints (permission dashboard:read).

Every number comes from the KPI reference queries in analytics/sql/kpi (docs/kpi-catalog.md),
so the API, the web portal and Power BI show the same values.
"""

from datetime import UTC, date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.domain.kpi import PeriodError, resolve_period
from app.modules.auth.dependencies import require_permission
from app.modules.auth.models import User
from app.modules.dashboard import service
from app.modules.dashboard.schemas import DashboardKpis, MonthlyTrend, VesselComparison

router = APIRouter(prefix="/dashboard", tags=["dashboard"])

Reader = Annotated[User, require_permission("dashboard:read")]
Db = Annotated[Session, Depends(get_db)]
Start = Annotated[
    date | None,
    Query(
        description="First day (inclusive). Default: 12 months before `end`",
        examples=["2025-12-01"],
    ),
]
End = Annotated[
    date | None,
    Query(
        description="Day after the last day (exclusive). Default: 1st of the current month",
        examples=["2026-12-01"],
    ),
]
VesselCode = Annotated[
    str | None,
    Query(
        description="Only this vessel; omit for the whole fleet",
        examples=["SIM-PSV-03"],
        max_length=20,
    ),
]
ERRORS = {
    401: {"description": "Not signed in"},
    403: {"description": "Missing permission dashboard:read"},
    404: {"description": "Vessel not found"},
    422: {"description": "Invalid period"},
}


def _period(start: date | None, end: date | None) -> tuple[date, date]:
    try:
        return resolve_period(start, end, datetime.now(UTC).date())
    except PeriodError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from None


def _not_found(error: Exception) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, str(error))


@router.get("/kpis", response_model=DashboardKpis, responses=ERRORS)
def kpis(
    user: Reader, db: Db, start: Start = None, end: End = None, vessel_code: VesselCode = None
):
    """The 8 dashboard cards and the number of overdue maintenance orders."""
    period = _period(start, end)
    try:
        return service.get_kpis(db, user, *period, vessel_code)
    except service.VesselNotFoundError as error:
        raise _not_found(error) from None


@router.get("/monthly", response_model=MonthlyTrend, responses=ERRORS)
def monthly(
    user: Reader, db: Db, start: Start = None, end: End = None, vessel_code: VesselCode = None
):
    """Month by month: utilization, fuel, CO2 and, with costs:read, cost against budget."""
    period = _period(start, end)
    try:
        return service.get_monthly(db, user, *period, vessel_code)
    except service.VesselNotFoundError as error:
        raise _not_found(error) from None


@router.get("/vessels", response_model=VesselComparison, responses=ERRORS)
def vessels(user: Reader, db: Db, start: Start = None, end: End = None):
    """One row per vessel for the period: utilization, fuel and, with costs:read, costs."""
    return service.get_vessel_comparison(db, user, *_period(start, end))
