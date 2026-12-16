"""Cost use cases: breakdowns by category, vessel and cost center, monthly cost against
budget, ledger lines and CSV.

Every figure comes from the reference queries in analytics/sql/kpi (total_operating_cost,
budget_variance, cost_by_category, cost_by_vessel, cost_by_cost_center).
"""

from datetime import date

from sqlalchemy.orm import Session

from app.core.csv_export import EXPORT_LIMIT, to_csv
from app.core.period import Period
from app.db import reference_queries as kpi_queries
from app.domain.kpi import month_slices, whole_months
from app.modules.audit import service as audit
from app.modules.auth.models import User
from app.modules.auth.service import ClientInfo
from app.modules.costs import repository
from app.modules.costs.schemas import (
    BudgetFigures,
    CategoryRow,
    CostCenterRow,
    CostLineOut,
    CostMonth,
    CostMonthly,
    CostSummary,
    VesselCostRow,
)

EXPORT_COLUMNS = tuple(CostLineOut.model_fields)


class VesselNotFoundError(Exception):
    pass


def _check_vessel(session: Session, vessel_code: str | None) -> None:
    if vessel_code is not None and not repository.vessel_exists(session, vessel_code):
        raise VesselNotFoundError(f"Vessel {vessel_code} not found")


def _params(start: date, end: date, vessel_code: str | None) -> dict:
    return {"period_start": start, "period_end": end, "vessel_code": vessel_code}


def summary(session: Session, period: Period, vessel_code: str | None) -> CostSummary:
    _check_vessel(session, vessel_code)
    params = _params(period.start, period.end, vessel_code)
    total = kpi_queries.run_kpi(session, "total_operating_cost", **params)
    return CostSummary(
        period=period,
        vessel_code=vessel_code,
        total_operating_cost_usd=total["total_operating_cost_usd"],
        by_category=[
            CategoryRow(**row)
            for row in kpi_queries.run_kpi_rows(session, "cost_by_category", **params)
        ],
        by_vessel=[
            VesselCostRow(**row)
            for row in kpi_queries.run_kpi_rows(session, "cost_by_vessel", **params)
        ],
        by_cost_center=[
            CostCenterRow(**row)
            for row in kpi_queries.run_kpi_rows(session, "cost_by_cost_center", **params)
        ],
    )


def monthly(session: Session, period: Period, vessel_code: str | None) -> CostMonthly:
    _check_vessel(session, vessel_code)
    months = []
    for month_start, month_end in month_slices(period.start, period.end):
        params = _params(month_start, month_end, vessel_code)
        budget = kpi_queries.run_kpi(session, "budget_variance", **params)
        total = kpi_queries.run_kpi(session, "total_operating_cost", **params)
        months.append(
            CostMonth(
                month=month_start,
                end=month_end,
                total_operating_cost_usd=total["total_operating_cost_usd"],
                **budget,
            )
        )
    whole = kpi_queries.run_kpi(
        session, "budget_variance", **_params(period.start, period.end, vessel_code)
    )
    return CostMonthly(
        period=period,
        vessel_code=vessel_code,
        budget_months_complete=whole_months(period.start, period.end),
        period_total=BudgetFigures(**whole),
        months=months,
    )


def list_lines(session: Session, filters, sort, descending, offset, limit):
    rows, total = repository.list_lines(session, filters, sort, descending, offset, limit)
    return [CostLineOut(**row) for row in rows], total


def export_csv(session: Session, actor: User, filters, sort, descending, client: ClientInfo):
    rows, _ = repository.list_lines(session, filters, sort, descending, 0, EXPORT_LIMIT)
    content = to_csv(EXPORT_COLUMNS, (CostLineOut(**row).model_dump() for row in rows))
    audit.record(
        session,
        "EXPORT",
        user_id=actor.id,
        entity_type="operational_cost",
        ip_address=client.ip_address,
        user_agent=client.user_agent,
        changes={
            "filters": {k: str(v) for k, v in filters.items() if v is not None},
            "rows": len(rows),
        },
    )
    session.commit()
    return content, len(rows)
