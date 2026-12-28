"""Audit trail endpoints: read only, permission audit:read (Administrator). The trail is
append-only in the database (a trigger refuses UPDATE, DELETE and TRUNCATE)."""

from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.core.csv_export import csv_response
from app.core.pagination import Page, Paging
from app.db.session import get_db
from app.domain.listing import SortError, parse_sort
from app.modules.audit import query
from app.modules.audit.schemas import AuditAction, AuditEntry, AuditFacets
from app.modules.auth.dependencies import require_permission
from app.modules.auth.models import User
from app.modules.auth.router import client_info

router = APIRouter(prefix="/audit", tags=["audit"])

Db = Annotated[Session, Depends(get_db)]
Reader = Annotated[User, require_permission("audit:read")]
DENIED = {401: {"description": "Not signed in"}, 403: {"description": "Missing permission"}}


class AuditFilters:
    def __init__(
        self,
        action: AuditAction | None = None,
        entity_type: Annotated[str | None, Query(max_length=50)] = None,
        entity_id: Annotated[int | None, Query(ge=1)] = None,
        user: Annotated[
            str | None, Query(max_length=100, description="Text in the user's email or name")
        ] = None,
        start: Annotated[date | None, Query(description="From this day (UTC)")] = None,
        end: Annotated[date | None, Query(description="Up to this day, included (UTC)")] = None,
        sort: Annotated[
            str | None,
            Query(description=f"One of {', '.join(query.SORT_COLUMNS)}; prefix - for descending"),
        ] = None,
    ) -> None:
        if start and end and end < start:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "end is before start")
        try:
            self.sort, self.descending = parse_sort(sort, tuple(query.SORT_COLUMNS), "-occurred_at")
        except SortError as error:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from None
        self.values = {
            "action": action,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "user": user,
            "start": query.utc_day(start),
            "end": query.utc_day(end + timedelta(days=1)) if end else None,
        }


Filters = Annotated[AuditFilters, Depends()]


@router.get("", response_model=Page[AuditEntry], responses=DENIED)
def list_entries(_: Reader, db: Db, paging: Paging, filters: Filters) -> Page[AuditEntry]:
    """Who did what and when, latest first."""
    items, total = query.list_entries(
        db, filters.values, filters.sort, filters.descending, paging.offset, paging.page_size
    )
    return Page.of(items, total, paging)


@router.get("/facets", response_model=AuditFacets, responses=DENIED)
def facets(_: Reader, db: Db) -> AuditFacets:
    """The values the filters can take."""
    return query.facets(db)


@router.get(
    "/export.csv",
    response_class=Response,
    responses={**DENIED, 200: {"content": {"text/csv": {}}, "description": "CSV file"}},
)
def export_entries(
    request: Request,
    _: Reader,
    actor: Annotated[User, require_permission("reports:export")],
    db: Db,
    filters: Filters,
) -> Response:
    """The filtered trail as a CSV file. The download itself is audited."""
    content, _rows = query.export_csv(
        db, actor, filters.values, filters.sort, filters.descending, client_info(request)
    )
    return csv_response(content, "audit_log.csv")
