"""Mission use cases: list, detail, performance KPIs, timeline, CSV. Read only (decision D21):
missions come from the pipeline, the API does not create or change them."""

from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.core.csv_export import EXPORT_LIMIT, to_csv
from app.db import reference_queries as kpi_queries
from app.domain.missions import cost_variance_pct, delay_hours, is_late
from app.modules.audit import service as audit
from app.modules.auth.dependencies import has_permission
from app.modules.auth.models import User
from app.modules.auth.service import ClientInfo
from app.modules.missions import repository
from app.modules.missions.models import Mission
from app.modules.missions.schemas import (
    MissionDetail,
    MissionOut,
    Performance,
    PerformanceRow,
    Timeline,
    TimelineBar,
    TimelineLane,
    TypePerformance,
)

EXPORT_COLUMNS = (
    "code", "vessel_code", "mission_type", "status", "origin", "destination", "planned_start",
    "planned_end", "actual_start", "actual_end", "late", "delay_hours", "estimated_cost_usd",
    "actual_cost_usd", "cost_variance_pct",
)  # fmt: skip
COST_FIELDS = ("estimated_cost_usd", "actual_cost_usd", "cost_variance_pct")
MAX_TIMELINE_DAYS = 92


class MissionNotFoundError(Exception):
    pass


class VesselNotFoundError(Exception):
    pass


class TimelineError(ValueError):
    pass


def can_see_costs(user: User) -> bool:
    return has_permission(user, "costs:read")


def now_utc() -> datetime:
    return datetime.now(UTC)


def _midnight(day: date) -> datetime:
    return datetime.combine(day, time.min, tzinfo=UTC)


def to_out(mission: Mission, costs: bool, now: datetime) -> MissionOut:
    args = (mission.status, mission.planned_end, mission.actual_end, now)
    return MissionOut(
        code=mission.code,
        vessel_code=mission.vessel.code,
        mission_type=mission.mission_type.code,
        status=mission.status,
        origin=mission.origin,
        destination=mission.destination,
        planned_start=mission.planned_start,
        planned_end=mission.planned_end,
        actual_start=mission.actual_start,
        actual_end=mission.actual_end,
        late=is_late(*args),
        delay_hours=delay_hours(*args),
        estimated_cost_usd=mission.estimated_cost_usd if costs else None,
        actual_cost_usd=mission.actual_cost_usd if costs else None,
        cost_variance_pct=(
            cost_variance_pct(mission.status, mission.estimated_cost_usd, mission.actual_cost_usd)
            if costs
            else None
        ),
    )


def list_missions(session: Session, user: User, filters, sort, descending, offset, limit):
    missions, total = repository.list_missions(session, filters, sort, descending, offset, limit)
    costs, now = can_see_costs(user), now_utc()
    return [to_out(mission, costs, now) for mission in missions], total


def get_detail(session: Session, user: User, code: str) -> MissionDetail:
    mission = repository.get_by_code(session, code)
    if mission is None:
        raise MissionNotFoundError(f"Mission {code} not found")
    costs = can_see_costs(user)
    fuel, records = repository.fuel_for(session, mission.id)
    return MissionDetail(
        **to_out(mission, costs, now_utc()).model_dump(),
        vessel_name=mission.vessel.name,
        mission_type_name=mission.mission_type.name,
        fuel_consumed_m3=fuel,
        fuel_records=records,
        costs_restricted=not costs,
    )


def _row(values: dict[str, Any], costs: bool) -> dict[str, Any]:
    return {**values, **({} if costs else dict.fromkeys(COST_FIELDS))}


def performance(
    session: Session, user: User, start: date, end: date, vessel_code: str | None
) -> Performance:
    if vessel_code and not repository.vessel_exists(session, vessel_code):
        raise VesselNotFoundError(f"Vessel {vessel_code} not found")
    costs = can_see_costs(user)
    params = {"period_start": start, "period_end": end, "vessel_code": vessel_code}
    fleet = kpi_queries.run_kpi(session, "mission_performance", **params)
    rows = kpi_queries.run_kpi_rows(session, "missions_by_type", **params)
    return Performance(
        period_start=start,
        period_end=end,
        vessel_code=vessel_code,
        fleet=PerformanceRow(**_row(fleet, costs)),
        by_type=[TypePerformance(**_row(row, costs)) for row in rows],
        status_counts=repository.status_counts(
            session, _midnight(start), _midnight(end), vessel_code
        ),
        costs_restricted=not costs,
    )


def default_window(today: date) -> tuple[date, date]:
    """Two weeks back and four weeks ahead: what is running now and what comes next."""
    return today - timedelta(days=14), today + timedelta(days=28)


def timeline(
    session: Session,
    start: date | None,
    end: date | None,
    vessel_code: str | None,
    mission_type: str | None,
) -> Timeline:
    now = now_utc()
    default_start, default_end = default_window(now.date())
    start = start or (end - timedelta(days=42) if end else default_start)
    end = end or start + timedelta(days=42)
    if end <= start:
        raise TimelineError("end must be after start (end is exclusive)")
    if (end - start).days > MAX_TIMELINE_DAYS:
        raise TimelineError(f"the timeline can show at most {MAX_TIMELINE_DAYS} days")
    if vessel_code and not repository.vessel_exists(session, vessel_code):
        raise VesselNotFoundError(f"Vessel {vessel_code} not found")
    vessels, missions = repository.timeline(
        session, _midnight(start), _midnight(end), vessel_code, mission_type
    )
    bars: dict[str, list[TimelineBar]] = {vessel.code: [] for vessel in vessels}
    for mission in missions:
        # The bar ends where the data says: the actual end, else the planned end. A mission
        # still open past its plan is flagged late but not stretched to today, so it never
        # overlaps the next mission of the same vessel (the export may be older than today).
        bars.setdefault(mission.vessel.code, []).append(
            TimelineBar(
                code=mission.code,
                mission_type=mission.mission_type.code,
                status=mission.status,
                start=mission.actual_start or mission.planned_start,
                end=mission.actual_end or mission.planned_end,
                planned_start=mission.planned_start,
                planned_end=mission.planned_end,
                late=is_late(mission.status, mission.planned_end, mission.actual_end, now),
            )
        )
    names = {vessel.code: vessel.name for vessel in vessels}
    names.update({mission.vessel.code: mission.vessel.name for mission in missions})
    return Timeline(
        start=start,
        end=end,
        now=now,
        lanes=[
            TimelineLane(vessel_code=code, vessel_name=names[code], missions=bars[code])
            for code in sorted(bars)
        ],
    )


def export_csv(session: Session, actor: User, filters, sort, descending, client: ClientInfo):
    missions, _ = repository.list_missions(session, filters, sort, descending, 0, EXPORT_LIMIT)
    costs, now = can_see_costs(actor), now_utc()
    content = to_csv(EXPORT_COLUMNS, (to_out(m, costs, now).model_dump() for m in missions))
    audit.record(
        session,
        "EXPORT",
        user_id=actor.id,
        entity_type="mission",
        ip_address=client.ip_address,
        user_agent=client.user_agent,
        changes={
            "filters": {k: str(v) for k, v in filters.items() if v is not None},
            "rows": len(missions),
        },
    )
    session.commit()
    return content, len(missions)
