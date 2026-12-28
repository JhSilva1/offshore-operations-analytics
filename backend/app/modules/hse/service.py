"""HSE use cases: the rates of a period (from the reference queries) and the event list.
Read only: HSE data comes from the pipeline (docs/simulation-assumptions.md)."""

from datetime import UTC, date, datetime

from sqlalchemy.orm import Session

from app.core.csv_export import EXPORT_LIMIT, to_csv
from app.db import reference_queries as kpi_queries
from app.modules.audit import service as audit
from app.modules.auth.models import User
from app.modules.auth.service import ClientInfo
from app.modules.hse import repository
from app.modules.hse.schemas import HseEventOut, HseMonth, HseRates, HseSummary, HseVessel

EXPORT_COLUMNS = (
    "code", "vessel_code", "mission_code", "equipment_code", "occurred_at", "event_type",
    "severity", "title", "lost_days", "status", "closed_at",
)  # fmt: skip


class VesselNotFoundError(Exception):
    pass


def now_utc() -> datetime:
    return datetime.now(UTC)


def summary(session: Session, start: date, end: date, vessel_code: str | None) -> HseSummary:
    if vessel_code and not repository.vessel_exists(session, vessel_code):
        raise VesselNotFoundError(f"Vessel {vessel_code} not found")
    params = {"period_start": start, "period_end": end, "vessel_code": vessel_code}
    rates = kpi_queries.run_kpi(session, "hse_rates", **params)
    months = kpi_queries.run_kpi_rows(session, "hse_monthly", **params)
    vessels = (
        []
        if vessel_code
        else kpi_queries.run_kpi_rows(session, "hse_by_vessel", period_start=start, period_end=end)
    )
    now = now_utc()
    last = repository.last_lost_time_injury(session, now, vessel_code)
    return HseSummary(
        period_start=start,
        period_end=end,
        vessel_code=vessel_code,
        rates=HseRates(**rates),
        months=[HseMonth(**row) for row in months],
        vessels=[HseVessel(**row) for row in vessels],
        last_lost_time_injury_at=last,
        days_since_lost_time_injury=(now.date() - last.astimezone(UTC).date()).days
        if last
        else None,
        open_investigations=repository.open_investigations(session, vessel_code),
    )


def _out(row) -> HseEventOut:
    event = row.HseEvent
    return HseEventOut(
        code=event.code,
        vessel_code=row.vessel_code,
        mission_code=row.mission_code,
        equipment_code=row.equipment_code,
        occurred_at=event.occurred_at,
        event_type=event.event_type,
        severity=event.severity,
        title=event.title,
        description=event.description,
        lost_days=event.lost_days,
        status=event.status,
        closed_at=event.closed_at,
    )


def list_events(session: Session, filters, sort, descending, offset, limit):
    rows, total = repository.list_events(session, filters, sort, descending, offset, limit)
    return [_out(row) for row in rows], total


def export_csv(session: Session, actor: User, filters, sort, descending, client: ClientInfo):
    rows, _ = repository.list_events(session, filters, sort, descending, 0, EXPORT_LIMIT)
    events = [_out(row) for row in rows]
    content = to_csv(EXPORT_COLUMNS, (event.model_dump() for event in events))
    audit.record(
        session,
        "EXPORT",
        user_id=actor.id,
        entity_type="hse_event",
        ip_address=client.ip_address,
        user_agent=client.user_agent,
        changes={
            "filters": {k: str(v) for k, v in filters.items() if v is not None},
            "rows": len(events),
        },
    )
    session.commit()
    return content, len(events)
