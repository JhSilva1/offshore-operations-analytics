"""The assistant's tools: a fixed, closed list of read-only queries (ADR-0012, decision D18).

The model can only ask for one of these by name with arguments. `run_tool` then:

1. refuses a name that is not on the list (there is no SQL tool, and no tool writes);
2. refuses a user whose role lacks the tool's permission (a Viewer cannot see costs);
3. validates the arguments with Pydantic: unknown fields, free text where a code is
   expected and impossible dates are refused before anything reaches the database;
4. switches the database transaction to READ ONLY, so even a faulty tool cannot write;
5. runs the same services and reference queries as the API and the dashboard, so a number
   from the assistant is the number on the page.

Each result carries a citation (tool, period or date, source) that the backend, not the
model, puts in the answer. Decimal values stay exact strings.

After a tool runs, the session's transaction is read-only: the caller rolls it back before
writing anything else (the audit row of step 6.5).
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from decimal import Decimal
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.domain.fleet import CODE_PATTERN as VESSEL_CODE_PATTERN
from app.domain.kpi import PeriodError, resolve_period, whole_months
from app.modules.auth.dependencies import has_permission
from app.modules.auth.models import User
from app.modules.dashboard import repository as dashboard_repository
from app.modules.dashboard import service as dashboard
from app.modules.equipment import service as equipment
from app.modules.maintenance import service as maintenance

EQUIPMENT_CODE_PATTERN = r"^SIM-[A-Z]{2,6}-\d{2,3}-[A-Z]{1,4}\d{1,2}$"
KPI_SOURCE = "KPI reference queries (analytics/sql/kpi), the same as the dashboard"
MAX_ORDERS = 50
MAX_ANOMALIES = 200

VesselCode = Annotated[str, Field(pattern=VESSEL_CODE_PATTERN, examples=["SIM-PSV-02"])]
EquipmentCode = Annotated[str, Field(pattern=EQUIPMENT_CODE_PATTERN, examples=["SIM-PSV-02-GE1"])]


class ToolRefusedError(Exception):
    """A tool call that was not run. `code` says why; `message` is safe to show."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class Citation:
    tool: str
    source: str
    period_start: date | None = None
    period_end: date | None = None  # exclusive
    as_of: date | None = None
    subject: str | None = None  # vessel or equipment code, when the tool was asked for one

    def as_dict(self) -> dict[str, Any]:
        return {key: _plain(value) for key, value in self.__dict__.items() if value is not None}


@dataclass(frozen=True)
class ToolResult:
    name: str
    arguments: dict[str, Any]
    data: dict[str, Any]
    citation: Citation

    def for_model(self) -> str:
        """What the model reads: the data and the citation as JSON."""
        return json.dumps(
            {"data": self.data, "citation": self.citation.as_dict()}, separators=(",", ":")
        )


class _Args(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class PeriodArgs(_Args):
    start: date | None = Field(None, description="YYYY-MM-DD, inclusive")
    end: date | None = Field(None, description="YYYY-MM-DD, exclusive")


class PeriodVesselArgs(PeriodArgs):
    vessel_code: VesselCode | None = Field(None, description="Omit for the fleet")


class OverdueArgs(_Args):
    vessel_code: VesselCode | None = None
    equipment_code: EquipmentCode | None = None


class AnomalyArgs(_Args):
    equipment_code: EquipmentCode
    start: date | None = None
    end: date | None = Field(None, description="Exclusive")

    @model_validator(mode="after")
    def _ordered(self) -> AnomalyArgs:
        if self.start and self.end and self.end <= self.start:
            raise ValueError("end must be after start (end is exclusive)")
        return self


class NoArgs(_Args):
    pass


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    permission: str
    args: type[_Args]
    run: Callable[[Session, User, Any], tuple[dict[str, Any], Citation]]

    def spec(self) -> dict[str, Any]:
        """OpenAI-style function definition."""
        schema = self.args.model_json_schema()
        schema.pop("title", None)
        return {
            "type": "function",
            "function": {"name": self.name, "description": self.description, "parameters": schema},
        }


def _plain(value: Any) -> Any:
    """JSON-safe copy: Decimal as an exact string, dates as ISO text."""
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, date | datetime):
        return value.isoformat()
    if isinstance(value, dict):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_plain(item) for item in value]
    return value


def today_utc() -> date:
    return datetime.now(UTC).date()


def _period(args: PeriodArgs) -> tuple[date, date]:
    try:
        return resolve_period(args.start, args.end, today_utc())
    except PeriodError as error:
        raise ToolRefusedError("invalid_arguments", str(error)) from None


# ---------------------------------------------------------------- the tools


def _kpis(session: Session, user: User, args: PeriodVesselArgs):
    start, end = _period(args)
    kpis = dashboard.get_kpis(session, user, start, end, args.vessel_code)
    data = {
        "kpis": {
            card.key: {
                "label": card.label,
                "value": card.value,
                "unit": card.unit,
                "restricted": card.restricted,
            }
            for card in kpis.cards
        },
        "overdue_orders_at_period_end": kpis.overdue_orders,
        "budget_months_complete": kpis.budget_months_complete,
    }
    citation = Citation("get_kpis", KPI_SOURCE, start, end, subject=args.vessel_code)
    return data, citation


def _vessels(session: Session) -> list[tuple[str, str, str, str]]:
    return dashboard_repository.list_vessels(session)


def _fuel_by_vessel(session: Session, user: User, args: PeriodArgs):
    start, end = _period(args)
    rows = []
    for code, _, _, _ in _vessels(session):
        fuel = dashboard_repository.run_kpi(
            session, "fuel_consumption", period_start=start, period_end=end, vessel_code=code
        )
        rows.append(
            {
                "vessel_code": code,
                "fuel_consumed_m3": fuel["fuel_consumed_m3"],
                "fuel_m3_per_operating_hour": fuel["fuel_m3_per_operating_hour"],
            }
        )
    rows.sort(key=lambda row: Decimal(row["fuel_consumed_m3"] or 0), reverse=True)
    return {"vessels": rows, "order": "most fuel first"}, Citation(
        "fuel_by_vessel", KPI_SOURCE, start, end
    )


def _cost_vs_budget(session: Session, user: User, args: PeriodVesselArgs):
    start, end = _period(args)
    vessels = [row for row in _vessels(session) if args.vessel_code in (None, row[0])]
    if args.vessel_code and not vessels:
        raise ToolRefusedError("not_found", f"Vessel {args.vessel_code} not found")
    params = {"period_start": start, "period_end": end}
    rows = []
    for code, _, _, _ in vessels:
        variance = dashboard_repository.run_kpi(
            session, "budget_variance", **params, vessel_code=code
        )
        total = dashboard_repository.run_kpi(
            session, "total_operating_cost", **params, vessel_code=code
        )
        rows.append(
            {
                "vessel_code": code,
                "total_operating_cost_usd": total["total_operating_cost_usd"],
                "budget_usd": variance["budget_usd"],
                "budget_variance_pct": variance["budget_variance_pct"],
                "over_budget": Decimal(variance["budget_variance_pct"] or 0) > 0,
            }
        )
    rows.sort(key=lambda row: Decimal(row["budget_variance_pct"] or 0), reverse=True)
    over = [row["vessel_code"] for row in rows if row["over_budget"]]
    data = {
        "over_budget_count": len(over),
        "over_budget_vessels": over,
        "vessels": rows,
        "order": "most over budget first",
        "budget_months_complete": whole_months(start, end),
    }
    if args.vessel_code is None:
        fleet_total = dashboard_repository.run_kpi(
            session, "budget_variance", **params, vessel_code=None
        )
        data["fleet"] = {
            "actual_usd": fleet_total["actual_usd"],
            "budget_usd": fleet_total["budget_usd"],
            "budget_variance_pct": fleet_total["budget_variance_pct"],
        }
    citation = Citation("cost_vs_budget", KPI_SOURCE, start, end, subject=args.vessel_code)
    return data, citation


def _overdue_orders(session: Session, user: User, args: OverdueArgs):
    filters = {
        "overdue": True,
        "vessel_code": args.vessel_code,
        "equipment_code": args.equipment_code,
    }
    orders, total = maintenance.list_orders(
        session, user, filters, "due_date", False, 0, MAX_ORDERS
    )
    data = {
        "overdue_orders": total,
        "listed": len(orders),
        "orders": [
            {
                "code": order.code,
                "equipment_code": order.equipment_code,
                "priority": order.priority,
                "due_date": order.due_date,
                "days_overdue": order.days_overdue,
            }
            for order in orders
        ],
        "order": "oldest due date first",
    }
    citation = Citation(
        "overdue_orders",
        "maintenance_orders open after their due date "
        "(the rule of analytics/sql/kpi/overdue_orders.sql)",
        as_of=maintenance.today_utc(),
        subject=args.equipment_code or args.vessel_code,
    )
    return data, citation


def _anomalies(session: Session, user: User, args: AnomalyArgs):
    start = datetime.combine(args.start, time(), UTC) if args.start else None
    end = datetime.combine(args.end, time(), UTC) if args.end else None
    try:
        series = equipment.get_anomalies(session, args.equipment_code, start, end, MAX_ANOMALIES)
    except equipment.ReadingWindowError as error:
        raise ToolRefusedError("invalid_arguments", str(error)) from None
    flags = [flag.model_dump() for flag in series.anomalies]
    readings = equipment.get_readings(session, args.equipment_code, series.start, series.end, 1)
    latest = equipment.get_detail(session, args.equipment_code).latest_reading
    data = {
        "equipment_code": series.equipment_code,
        "window_days": (series.end - series.start).days,
        "readings_in_window": bool(readings.readings),
        "latest_reading_at": latest.recorded_at if latest else None,
        "flagged_readings": len(flags),
        "by_kind": {kind: sum(f["kind"] == kind for f in flags) for kind in ("spike", "drift")},
        "anomalies": flags,
        "truncated": series.truncated,
        "detector_version": series.detector_version,
        "note": "A flag is a warning to look at the equipment, not a diagnosis.",
    }
    if not readings.readings:
        data["note"] = (
            "No readings in this window, so no flags can exist here. Leave start and end out "
            "to get the 30 days up to the latest reading."
        )
    citation = Citation(
        "equipment_anomalies",
        "equipment_anomalies: statistical anomaly detection (docs/anomaly-detection.md)",
        series.start.date(),
        series.end.date(),
        subject=series.equipment_code,
    )
    return data, citation


def _list_vessels(session: Session, user: User, args: NoArgs):
    vessels = _vessels(session)
    data = {
        "vessels": len(vessels),
        "fleet": [
            {"code": code, "type": vessel_type, "status": status}
            for code, _, vessel_type, status in vessels
        ],
    }
    return data, Citation("list_vessels", "vessels table", as_of=today_utc())


TOOLS: dict[str, Tool] = {
    tool.name: tool
    for tool in (
        Tool(
            "get_kpis",
            "Dashboard KPIs (utilization, cost, budget variance, fuel, CO2, MTBF, MTTR, "
            "maintenance compliance) for a period; fleet or one vessel.",
            "dashboard:read",
            PeriodVesselArgs,
            _kpis,
        ),
        Tool(
            "fuel_by_vessel",
            "Fuel burned by each vessel in a period, most first.",
            "fuel:read",
            PeriodArgs,
            _fuel_by_vessel,
        ),
        Tool(
            "cost_vs_budget",
            "Cost vs budget by vessel for a period, most over budget first; positive variance "
            "is over budget.",
            "costs:read",
            PeriodVesselArgs,
            _cost_vs_budget,
        ),
        Tool(
            "overdue_orders",
            "Maintenance orders open past their due date today; fleet, a vessel or equipment.",
            "maintenance:read",
            OverdueArgs,
            _overdue_orders,
        ),
        Tool(
            "equipment_anomalies",
            "Anomaly flags (spike or drift) of one piece of equipment. For 'last 30 days' or "
            "'recent', leave start and end out: the default is the 30 days up to its latest "
            "reading.",
            "equipment:read",
            AnomalyArgs,
            _anomalies,
        ),
        Tool(
            "list_vessels",
            "Every vessel: code, type and status.",
            "vessels:read",
            NoArgs,
            _list_vessels,
        ),
    )
}


def available_tools(user: User) -> list[Tool]:
    """The tools this user's role may run; the model is only told about these."""
    return [tool for tool in TOOLS.values() if has_permission(user, tool.permission)]


def _validation_message(error: ValidationError) -> str:
    first = error.errors()[0]
    where = ".".join(str(part) for part in first.get("loc", ())) or "arguments"
    return f"{where}: {first.get('msg', 'invalid value')}"


def run_tool(
    session: Session,
    user: User,
    name: str,
    arguments: dict[str, Any],
    tools: dict[str, Tool] | None = None,
) -> ToolResult:
    """Check and run one tool call. Raises ToolRefusedError instead of running a bad one."""
    tool = (tools or TOOLS).get(name)
    if tool is None:
        raise ToolRefusedError("unknown_tool", f"There is no tool named {name!r}.")
    if not has_permission(user, tool.permission):
        raise ToolRefusedError(
            "forbidden", f"Your role cannot use {name} (it needs {tool.permission})."
        )
    try:
        args = tool.args.model_validate(arguments)
    except ValidationError as error:
        raise ToolRefusedError("invalid_arguments", _validation_message(error)) from None

    session.execute(text("SET TRANSACTION READ ONLY"))
    try:
        data, citation = tool.run(session, user, args)
    except ToolRefusedError:
        raise
    except (
        dashboard.VesselNotFoundError,
        equipment.EquipmentNotFoundError,
    ) as error:
        raise ToolRefusedError("not_found", str(error)) from None
    except DBAPIError as error:
        if "read-only transaction" in str(error.orig):
            raise ToolRefusedError(
                "read_only_violation", "The tool tried to change data and was stopped."
            ) from None
        raise
    return ToolResult(name, args.model_dump(mode="json", exclude_none=True), _plain(data), citation)
