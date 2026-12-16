"""Dashboard use cases: run the reference queries for a period and shape the answer.

Cost values are hidden (null, restricted) for roles without costs:read, such as Viewer.
"""

from datetime import date

from sqlalchemy.orm import Session

from app.domain.kpi import CARDS, month_slices, whole_months
from app.modules.auth.dependencies import has_permission
from app.modules.auth.models import User
from app.modules.dashboard import repository
from app.modules.dashboard.schemas import (
    DashboardKpis,
    KpiCard,
    MonthlyPoint,
    MonthlyTrend,
    Period,
    VesselComparison,
    VesselRow,
)


class VesselNotFoundError(Exception):
    pass


def can_see_costs(user: User) -> bool:
    return has_permission(user, "costs:read")


def _params(start: date, end: date, vessel_code: str | None) -> dict:
    return {"period_start": start, "period_end": end, "vessel_code": vessel_code}


def _check_vessel(session: Session, vessel_code: str | None) -> None:
    if vessel_code is not None and not repository.vessel_exists(session, vessel_code):
        raise VesselNotFoundError(f"Vessel {vessel_code} not found")


def get_kpis(
    session: Session, user: User, start: date, end: date, vessel_code: str | None
) -> DashboardKpis:
    _check_vessel(session, vessel_code)
    costs = can_see_costs(user)
    params = _params(start, end, vessel_code)
    cards = []
    for spec in CARDS:
        if spec.cost_sensitive and not costs:
            value, details, restricted = None, {}, True
        else:
            row = repository.run_kpi(session, spec.query, **params)
            value = row.pop(spec.value_column)
            details, restricted = row, False
        cards.append(
            KpiCard(
                key=spec.key,
                label=spec.label,
                unit=spec.unit,
                better=spec.better,
                value=value,
                restricted=restricted,
                details=details,
            )
        )
    overdue = repository.run_kpi(session, "overdue_orders", as_of=end, vessel_code=vessel_code)
    return DashboardKpis(
        period=Period(start=start, end=end),
        vessel_code=vessel_code,
        budget_months_complete=whole_months(start, end),
        cards=cards,
        overdue_orders=overdue["overdue_orders"],
    )


def get_monthly(
    session: Session, user: User, start: date, end: date, vessel_code: str | None
) -> MonthlyTrend:
    _check_vessel(session, vessel_code)
    costs = can_see_costs(user)
    months = []
    for month_start, month_end in month_slices(start, end):
        params = _params(month_start, month_end, vessel_code)
        utilization = repository.run_kpi(session, "fleet_utilization", **params)
        co2 = repository.run_kpi(session, "co2_emissions", **params)
        total = budget = None
        if costs:
            total = repository.run_kpi(session, "total_operating_cost", **params)
            budget = repository.run_kpi(session, "budget_variance", **params)
        months.append(
            MonthlyPoint(
                month=month_start,
                end=month_end,
                fleet_utilization_pct=utilization["fleet_utilization_pct"],
                fuel_consumed_m3=co2["fuel_consumed_m3"],
                co2_estimated_t=co2["co2_estimated_t"],
                total_operating_cost_usd=total["total_operating_cost_usd"] if total else None,
                actual_usd=budget["actual_usd"] if budget else None,
                budget_usd=budget["budget_usd"] if budget else None,
            )
        )
    return MonthlyTrend(
        period=Period(start=start, end=end),
        vessel_code=vessel_code,
        costs_restricted=not costs,
        months=months,
    )


def get_vessel_comparison(session: Session, user: User, start: date, end: date) -> VesselComparison:
    costs = can_see_costs(user)
    rows = []
    for code, name, vessel_type, status in repository.list_vessels(session):
        params = _params(start, end, code)
        utilization = repository.run_kpi(session, "fleet_utilization", **params)
        fuel = repository.run_kpi(session, "fuel_consumption", **params)
        total = variance = None
        if costs:
            total = repository.run_kpi(session, "total_operating_cost", **params)
            variance = repository.run_kpi(session, "budget_variance", **params)
        rows.append(
            VesselRow(
                vessel_code=code,
                vessel_name=name,
                vessel_type=vessel_type,
                status=status,
                fleet_utilization_pct=utilization["fleet_utilization_pct"],
                fuel_consumed_m3=fuel["fuel_consumed_m3"],
                fuel_m3_per_operating_hour=fuel["fuel_m3_per_operating_hour"],
                total_operating_cost_usd=total["total_operating_cost_usd"] if total else None,
                budget_variance_pct=variance["budget_variance_pct"] if variance else None,
            )
        )
    return VesselComparison(
        period=Period(start=start, end=end), costs_restricted=not costs, vessels=rows
    )
