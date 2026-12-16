"""Fuel use cases: period summary, daily and monthly series, record list and CSV.

Every figure comes from the reference queries in analytics/sql/kpi (fuel_consumption,
co2_emissions, fuel_by_day, fuel_by_mode), so the API shows the dashboard's numbers.
"""

from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from app.core.csv_export import EXPORT_LIMIT, to_csv
from app.core.period import Period
from app.db import reference_queries as kpi_queries
from app.domain.fuel import check_daily_period
from app.domain.kpi import month_slices
from app.modules.audit import service as audit
from app.modules.auth.dependencies import has_permission
from app.modules.auth.models import User
from app.modules.auth.service import ClientInfo
from app.modules.fuel import repository
from app.modules.fuel.schemas import (
    FuelDaily,
    FuelDay,
    FuelMonth,
    FuelMonthly,
    FuelRecordOut,
    FuelSummary,
    FuelTotals,
    ModeRow,
)

EXPORT_COLUMNS = tuple(FuelRecordOut.model_fields)
COST_FIELDS = ("fuel_price_usd_per_m3", "fuel_cost_usd")


class VesselNotFoundError(Exception):
    pass


def _check_vessel(session: Session, vessel_code: str | None) -> None:
    if vessel_code is not None and not repository.vessel_exists(session, vessel_code):
        raise VesselNotFoundError(f"Vessel {vessel_code} not found")


def _params(start: date, end: date, vessel_code: str | None) -> dict:
    return {"period_start": start, "period_end": end, "vessel_code": vessel_code}


def _totals(session: Session, params: dict) -> FuelTotals:
    fuel = kpi_queries.run_kpi(session, "fuel_consumption", **params)
    co2 = kpi_queries.run_kpi(session, "co2_emissions", **params)
    return FuelTotals(**fuel, co2_estimated_t=co2["co2_estimated_t"])


def summary(session: Session, period: Period, vessel_code: str | None) -> FuelSummary:
    _check_vessel(session, vessel_code)
    params = _params(period.start, period.end, vessel_code)
    modes = kpi_queries.run_kpi_rows(session, "fuel_by_mode", **params)
    return FuelSummary(
        period=period,
        vessel_code=vessel_code,
        totals=_totals(session, params),
        by_mode=[ModeRow(**row) for row in modes],
    )


def daily(session: Session, period: Period, vessel_code: str | None) -> FuelDaily:
    check_daily_period(period.start, period.end)
    _check_vessel(session, vessel_code)
    rows = kpi_queries.run_kpi_rows(
        session, "fuel_by_day", **_params(period.start, period.end, vessel_code)
    )
    return FuelDaily(period=period, vessel_code=vessel_code, days=[FuelDay(**row) for row in rows])


def monthly(session: Session, period: Period, vessel_code: str | None) -> FuelMonthly:
    _check_vessel(session, vessel_code)
    months = [
        FuelMonth(
            month=month_start,
            end=month_end,
            **_totals(session, _params(month_start, month_end, vessel_code)).model_dump(),
        )
        for month_start, month_end in month_slices(period.start, period.end)
    ]
    return FuelMonthly(period=period, vessel_code=vessel_code, months=months)


def _out(row: dict[str, Any], costs: bool) -> FuelRecordOut:
    if not costs:
        row = {**row, **dict.fromkeys(COST_FIELDS)}
    return FuelRecordOut(**row)


def list_records(session: Session, user: User, filters, sort, descending, offset, limit):
    rows, total = repository.list_records(session, filters, sort, descending, offset, limit)
    costs = has_permission(user, "costs:read")
    return [_out(row, costs) for row in rows], total


def export_csv(session: Session, actor: User, filters, sort, descending, client: ClientInfo):
    rows, _ = repository.list_records(session, filters, sort, descending, 0, EXPORT_LIMIT)
    costs = has_permission(actor, "costs:read")
    content = to_csv(EXPORT_COLUMNS, (_out(row, costs).model_dump() for row in rows))
    audit.record(
        session,
        "EXPORT",
        user_id=actor.id,
        entity_type="fuel_record",
        ip_address=client.ip_address,
        user_agent=client.user_agent,
        changes={
            "filters": {k: str(v) for k, v in filters.items() if v is not None},
            "rows": len(rows),
        },
    )
    session.commit()
    return content, len(rows)
