"""Maintenance use cases: list, detail, open, update along the workflow, reliability, CSV.

Every change is audited. Completing an order does not add a cost line or change the
equipment's status yet: in the MVP the API writes only vessels and orders (decision D11).
"""

from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.core.csv_export import EXPORT_LIMIT, to_csv
from app.db import reference_queries as kpi_queries
from app.domain.audit import changed_fields
from app.domain.maintenance import (
    FINAL_STATUSES,
    OrderRuleError,
    check_failure_mode,
    check_transition,
    days_overdue,
    downtime_hours,
    is_overdue,
)
from app.modules.audit import service as audit
from app.modules.auth.dependencies import has_permission
from app.modules.auth.models import User
from app.modules.auth.service import ClientInfo
from app.modules.maintenance import repository
from app.modules.maintenance.models import MaintenanceOrder
from app.modules.maintenance.schemas import (
    EquipmentReliability,
    FleetReliability,
    OrderCreate,
    OrderDetail,
    OrderOut,
    OrderUpdate,
    Reliability,
)

EXPORT_COLUMNS = (
    "code", "equipment_code", "vessel_code", "maintenance_type", "priority", "status", "title",
    "failure_mode", "opened_at", "due_date", "started_at", "completed_at", "downtime_hours",
    "labor_cost", "parts_cost", "overdue", "days_overdue",
)  # fmt: skip


class OrderNotFoundError(Exception):
    pass


class EquipmentNotFoundError(Exception):
    pass


def can_see_costs(user: User) -> bool:
    return has_permission(user, "costs:read")


def today_utc() -> date:
    return datetime.now(UTC).date()


def to_out(order: MaintenanceOrder, costs: bool, today: date) -> OrderOut:
    return OrderOut(
        code=order.code,
        equipment_code=order.equipment.code,
        vessel_code=order.equipment.vessel.code,
        maintenance_type=order.maintenance_type.code,
        priority=order.priority,
        status=order.status,
        title=order.title,
        failure_mode=order.failure_mode,
        opened_at=order.opened_at,
        due_date=order.due_date,
        started_at=order.started_at,
        completed_at=order.completed_at,
        downtime_hours=order.downtime_hours,
        labor_cost=order.labor_cost if costs else None,
        parts_cost=order.parts_cost if costs else None,
        overdue=is_overdue(order.status, order.due_date, today),
        days_overdue=days_overdue(order.status, order.due_date, today),
    )


def to_detail(order: MaintenanceOrder, costs: bool, today: date) -> OrderDetail:
    return OrderDetail(
        **to_out(order, costs, today).model_dump(),
        description=order.description,
        equipment_name=order.equipment.name,
        equipment_criticality=order.equipment.criticality,
        vessel_name=order.equipment.vessel.name,
        costs_restricted=not costs,
    )


def _snapshot(order: MaintenanceOrder) -> dict[str, Any]:
    fields = (
        "status", "priority", "title", "description", "failure_mode", "due_date", "started_at",
        "completed_at", "downtime_hours", "labor_cost", "parts_cost",
    )  # fmt: skip
    return {field: getattr(order, field) for field in fields}


def _get(session: Session, code: str) -> MaintenanceOrder:
    order = repository.get_by_code(session, code)
    if order is None:
        raise OrderNotFoundError(f"Order {code} not found")
    return order


def list_orders(session: Session, user: User, filters, sort, descending, offset, limit):
    today = today_utc()
    orders, total = repository.list_orders(session, filters, today, sort, descending, offset, limit)
    costs = can_see_costs(user)
    return [to_out(order, costs, today) for order in orders], total


def get_detail(session: Session, user: User, code: str) -> OrderDetail:
    return to_detail(_get(session, code), can_see_costs(user), today_utc())


def create_order(
    session: Session, actor: User, data: OrderCreate, client: ClientInfo
) -> OrderDetail:
    equipment = repository.get_equipment(session, data.equipment_code)
    if equipment is None:
        raise EquipmentNotFoundError(f"Equipment {data.equipment_code} not found")
    check_failure_mode(data.maintenance_type, data.failure_mode)
    today = today_utc()
    if data.due_date is not None and data.due_date < today:
        raise OrderRuleError("due_date cannot be in the past")
    order = repository.add(
        session,
        MaintenanceOrder(
            code=repository.next_app_code(session),
            equipment_id=equipment.id,
            maintenance_type_id=repository.get_type(session, data.maintenance_type).id,
            priority=data.priority,
            status="open",
            title=data.title.strip(),
            description=data.description,
            failure_mode=data.failure_mode,
            opened_at=datetime.now(UTC),
            due_date=data.due_date,
            created_by_user_id=actor.id,
        ),
    )
    audit.record(
        session,
        "CREATE",
        user_id=actor.id,
        entity_type="maintenance_order",
        entity_id=order.id,
        ip_address=client.ip_address,
        user_agent=client.user_agent,
        changes={
            "code": {"before": None, "after": order.code},
            "equipment_code": {"before": None, "after": equipment.code},
            **changed_fields({}, _snapshot(order)),
        },
    )
    session.commit()
    return get_detail(session, actor, order.code)


def update_order(
    session: Session, actor: User, code: str, data: OrderUpdate, client: ClientInfo
) -> OrderDetail:
    order = _get(session, code)
    if order.status in FINAL_STATUSES:
        raise OrderRuleError(f"Order {code} is {order.status} and can no longer change")
    changes = data.model_dump(exclude_unset=True)
    for field in ("status", "priority", "title"):
        if field in changes and changes[field] is None:
            raise OrderRuleError(f"{field} cannot be empty")
    before = _snapshot(order)
    now = datetime.now(UTC)

    new_status = changes.pop("status", order.status)
    check_transition(order.status, new_status)
    if "failure_mode" in changes:
        check_failure_mode(order.maintenance_type.code, changes["failure_mode"])
    for field, value in changes.items():
        setattr(order, field, value)
    if new_status == "in_progress" and order.started_at is None:
        order.started_at = now
    if new_status == "completed":
        order.completed_at = now
        if "downtime_hours" not in changes:
            order.downtime_hours = downtime_hours(order.started_at, now)
    order.status = new_status
    if order.title is not None:
        order.title = order.title.strip()

    diff = changed_fields(before, _snapshot(order))
    if diff:
        audit.record(
            session,
            "UPDATE",
            user_id=actor.id,
            entity_type="maintenance_order",
            entity_id=order.id,
            ip_address=client.ip_address,
            user_agent=client.user_agent,
            changes=diff,
        )
    session.commit()
    return get_detail(session, actor, order.code)


def reliability(
    session: Session, start: date, end: date, vessel_code: str | None, limit: int
) -> Reliability:
    """Fleet MTBF/MTTR (mtbf.sql, mttr.sql) and the per-item breakdown
    (reliability_by_equipment.sql): the same definitions, from the reference queries."""
    params = {"period_start": start, "period_end": end, "vessel_code": vessel_code}
    mtbf = kpi_queries.run_kpi(session, "mtbf", **params)
    mttr = kpi_queries.run_kpi(session, "mttr", **params)
    rows = kpi_queries.run_kpi_rows(session, "reliability_by_equipment", **params)
    return Reliability(
        period_start=start,
        period_end=end,
        vessel_code=vessel_code,
        fleet=FleetReliability(
            run_hours=mtbf["run_hours"],
            failures=mtbf["failures"],
            mtbf_h=mtbf["mtbf_h"],
            repairs=mttr["repairs"],
            mttr_h=mttr["mttr_h"],
        ),
        equipment=[EquipmentReliability(**row) for row in rows[:limit]],
    )


def export_csv(session: Session, actor: User, filters, sort, descending, client: ClientInfo):
    today = today_utc()
    orders, _ = repository.list_orders(session, filters, today, sort, descending, 0, EXPORT_LIMIT)
    costs = can_see_costs(actor)
    content = to_csv(EXPORT_COLUMNS, (to_out(order, costs, today).model_dump() for order in orders))
    audit.record(
        session,
        "EXPORT",
        user_id=actor.id,
        entity_type="maintenance_order",
        ip_address=client.ip_address,
        user_agent=client.user_agent,
        changes={
            "filters": {k: str(v) for k, v in filters.items() if v is not None},
            "rows": len(orders),
        },
    )
    session.commit()
    return content, len(orders)
