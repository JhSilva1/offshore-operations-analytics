"""Alert endpoints: alerts:read to see them, alerts:write to acknowledge and resolve.
There is no endpoint to create or delete an alert: only the rules raise them (D22)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.core.csv_export import csv_response
from app.core.pagination import Page, Paging
from app.db.session import get_db
from app.domain.listing import SortError, parse_sort
from app.modules.alerts import service
from app.modules.alerts.repository import SORT_COLUMNS
from app.modules.alerts.schemas import AlertOut, AlertSummary, ResolveBody, RuleCode, Severity
from app.modules.auth.dependencies import require_permission
from app.modules.auth.models import User
from app.modules.auth.router import client_info

router = APIRouter(prefix="/alerts", tags=["alerts"])

Db = Annotated[Session, Depends(get_db)]
Reader = Annotated[User, require_permission("alerts:read")]
Writer = Annotated[User, require_permission("alerts:write")]
DENIED = {401: {"description": "Not signed in"}, 403: {"description": "Missing permission"}}
NOT_FOUND = {404: {"description": "Alert not found"}}
CONFLICT = {409: {"description": "Already acknowledged or resolved"}}


class AlertFilters:
    def __init__(
        self,
        state: Annotated[
            str,
            Query(
                pattern="^(unresolved|open|acknowledged|resolved|all)$",
                description="unresolved (default) = open + acknowledged",
            ),
        ] = "unresolved",
        severity: Severity | None = None,
        rule_code: RuleCode | None = None,
        vessel_code: Annotated[str | None, Query(max_length=20)] = None,
        search: Annotated[
            str | None, Query(max_length=100, description="Text in the title")
        ] = None,
        sort: Annotated[
            str | None,
            Query(description=f"One of {', '.join(SORT_COLUMNS)}; prefix - for descending"),
        ] = None,
    ) -> None:
        try:
            self.sort, self.descending = parse_sort(sort, tuple(SORT_COLUMNS), "-severity")
        except SortError as error:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from None
        self.values = {
            "state": None if state == "all" else state,
            "severity": severity,
            "rule_code": rule_code,
            "vessel_code": vessel_code,
            "search": search,
        }


def _http(error: Exception) -> HTTPException:
    if isinstance(error, service.AlertNotFoundError):
        return HTTPException(status.HTTP_404_NOT_FOUND, str(error))
    return HTTPException(status.HTTP_409_CONFLICT, str(error))


@router.get("", response_model=Page[AlertOut], responses=DENIED)
def list_alerts(
    user: Reader, db: Db, paging: Paging, filters: Annotated[AlertFilters, Depends()]
) -> Page[AlertOut]:
    """Alerts not resolved by default, the most severe and latest first."""
    items, total = service.list_alerts(
        db, user, filters.values, filters.sort, filters.descending, paging.offset, paging.page_size
    )
    return Page.of(items, total, paging)


@router.get(
    "/export.csv",
    response_class=Response,
    responses={**DENIED, 200: {"content": {"text/csv": {}}, "description": "CSV file"}},
)
def export_alerts(
    request: Request,
    _: Reader,
    actor: Annotated[User, require_permission("reports:export")],
    db: Db,
    filters: Annotated[AlertFilters, Depends()],
) -> Response:
    """The filtered alerts as a CSV file (simulated data). The download is audited."""
    content, _rows = service.export_csv(
        db, actor, filters.values, filters.sort, filters.descending, client_info(request)
    )
    return csv_response(content, "alerts.csv")


@router.get("/summary", response_model=AlertSummary, responses=DENIED)
def summary(_: Reader, db: Db) -> AlertSummary:
    """How many alerts wait for someone, for the menu badge."""
    return service.summary(db)


@router.get("/{alert_id}", response_model=AlertOut, responses={**DENIED, **NOT_FOUND})
def get_alert(alert_id: int, user: Reader, db: Db) -> AlertOut:
    try:
        return service.get(db, user, alert_id)
    except service.AlertNotFoundError as error:
        raise _http(error) from None


@router.post(
    "/{alert_id}/acknowledge",
    response_model=AlertOut,
    responses={**DENIED, **NOT_FOUND, **CONFLICT},
)
def acknowledge(alert_id: int, request: Request, actor: Writer, db: Db) -> AlertOut:
    """Someone has seen it and is on it. Audited."""
    try:
        return service.acknowledge(db, actor, alert_id, client_info(request))
    except (service.AlertNotFoundError, service.AlertStateError) as error:
        raise _http(error) from None


@router.post(
    "/{alert_id}/resolve",
    response_model=AlertOut,
    responses={**DENIED, **NOT_FOUND, **CONFLICT},
)
def resolve(
    alert_id: int, request: Request, actor: Writer, db: Db, body: ResolveBody | None = None
) -> AlertOut:
    """Close it, with an optional note on what was done. Also acknowledges it. Audited. The
    rules never reopen an alert resolved by a person (docs/alerts.md)."""
    try:
        note = body.note if body else None
        return service.resolve(db, actor, alert_id, note, client_info(request))
    except (service.AlertNotFoundError, service.AlertStateError) as error:
        raise _http(error) from None
