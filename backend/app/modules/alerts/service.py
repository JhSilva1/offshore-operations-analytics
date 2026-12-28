"""Alert use cases: list, summary, acknowledge, resolve. Alerts are raised only by the
pipelines command (docs/alerts.md, decision D22); here people see and handle them, audited."""

from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.core.csv_export import EXPORT_LIMIT, to_csv
from app.modules.alerts import repository
from app.modules.alerts.models import Alert
from app.modules.alerts.schemas import AlertOut, AlertSummary
from app.modules.audit import service as audit
from app.modules.auth.dependencies import has_permission
from app.modules.auth.models import User
from app.modules.auth.service import ClientInfo

COST_KEYS = ("actual_usd", "budget_usd", "variance_pct")
EXPORT_COLUMNS = (
    "id", "rule_code", "severity", "state", "title", "vessel_code", "equipment_code",
    "order_code", "triggered_at", "acknowledged_at", "acknowledged_by", "resolved_at",
    "resolved_by", "resolution_note",
)  # fmt: skip


class AlertNotFoundError(Exception):
    pass


class AlertStateError(Exception):
    """The alert is already in the state asked for (409)."""


def _state(alert: Alert) -> str:
    if alert.resolved_at is not None:
        return "resolved"
    return "acknowledged" if alert.acknowledged_at is not None else "open"


def _restricted(alert: Alert) -> dict[str, Any]:
    """A budget alert without its figures: vessel and month only."""
    context = {k: v for k, v in alert.context.items() if k not in COST_KEYS}
    month = context.get("month", "")
    try:
        label = date.fromisoformat(f"{month}-01").strftime("%B %Y")
    except ValueError:
        label = month
    return {
        "title": f"{context.get('vessel_code', 'Vessel')} over budget in {label}",
        "message": "The amounts need the costs:read permission.",
        "context": context,
    }


def to_out(row, costs: bool) -> AlertOut:
    alert: Alert = row.Alert
    hide = alert.rule_code == "BUDGET_OVERRUN" and not costs
    shown = (
        _restricted(alert)
        if hide
        else {"title": alert.title, "message": alert.message, "context": alert.context}
    )
    resolved_by = row.resolved_by
    if alert.resolved_at is not None and alert.resolved_by_user_id is None and not resolved_by:
        resolved_by = "rule"
    return AlertOut(
        id=alert.id,
        rule_code=alert.rule_code,
        severity=alert.severity,
        state=_state(alert),
        vessel_code=row.vessel_code,
        equipment_code=row.equipment_code,
        order_code=alert.context.get("order_code"),
        triggered_at=alert.triggered_at,
        acknowledged_at=alert.acknowledged_at,
        acknowledged_by=row.acknowledged_by,
        resolved_at=alert.resolved_at,
        resolved_by=resolved_by,
        resolution_note=alert.context.get("resolution_note"),
        costs_restricted=hide,
        **shown,
    )


def list_alerts(session: Session, user: User, filters, sort, descending, offset, limit):
    rows, total = repository.list_alerts(session, filters, sort, descending, offset, limit)
    costs = has_permission(user, "costs:read")
    return [to_out(row, costs) for row in rows], total


def get(session: Session, user: User, alert_id: int) -> AlertOut:
    row = repository.get_row(session, alert_id)
    if row is None:
        raise AlertNotFoundError(f"Alert {alert_id} not found")
    return to_out(row, has_permission(user, "costs:read"))


def summary(session: Session) -> AlertSummary:
    return AlertSummary(**repository.summary(session))


def _locked(session: Session, alert_id: int) -> Alert:
    alert = repository.get_for_update(session, alert_id)
    if alert is None:
        raise AlertNotFoundError(f"Alert {alert_id} not found")
    if alert.resolved_at is not None:
        raise AlertStateError(f"Alert {alert_id} is already resolved")
    return alert


def _audit(session, actor: User, alert: Alert, changes: dict, client: ClientInfo) -> None:
    audit.record(
        session,
        "UPDATE",
        user_id=actor.id,
        entity_type="alert",
        entity_id=alert.id,
        ip_address=client.ip_address,
        user_agent=client.user_agent,
        changes={"rule_code": alert.rule_code, **changes},
    )


def acknowledge(session: Session, actor: User, alert_id: int, client: ClientInfo) -> AlertOut:
    alert = _locked(session, alert_id)
    if alert.acknowledged_at is not None:
        raise AlertStateError(f"Alert {alert_id} is already acknowledged")
    alert.acknowledged_at = datetime.now(UTC)
    alert.acknowledged_by_user_id = actor.id
    _audit(session, actor, alert, {"state": {"before": "open", "after": "acknowledged"}}, client)
    session.commit()
    return get(session, actor, alert_id)


def resolve(
    session: Session, actor: User, alert_id: int, note: str | None, client: ClientInfo
) -> AlertOut:
    """Resolving also acknowledges an alert nobody had acknowledged yet."""
    alert = _locked(session, alert_id)
    now = datetime.now(UTC)
    before = _state(alert)
    if alert.acknowledged_at is None:
        alert.acknowledged_at = now
        alert.acknowledged_by_user_id = actor.id
    alert.resolved_at = max(now, alert.triggered_at)
    alert.resolved_by_user_id = actor.id
    note = (note or "").strip() or None
    if note:
        alert.context = {**alert.context, "resolution_note": note}
    changes: dict[str, Any] = {"state": {"before": before, "after": "resolved"}}
    if note:
        changes["note"] = note
    _audit(session, actor, alert, changes, client)
    session.commit()
    return get(session, actor, alert_id)


def export_csv(session: Session, actor: User, filters, sort, descending, client: ClientInfo):
    """The filtered alerts as CSV, with the same cost rule as the list. Audited."""
    rows, _ = repository.list_alerts(session, filters, sort, descending, 0, EXPORT_LIMIT)
    costs = has_permission(actor, "costs:read")
    alerts = [to_out(row, costs) for row in rows]
    content = to_csv(EXPORT_COLUMNS, (alert.model_dump() for alert in alerts))
    audit.record(
        session,
        "EXPORT",
        user_id=actor.id,
        entity_type="alert",
        ip_address=client.ip_address,
        user_agent=client.user_agent,
        changes={
            "filters": {k: str(v) for k, v in filters.items() if v is not None},
            "rows": len(alerts),
        },
    )
    session.commit()
    return content, len(alerts)
