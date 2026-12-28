"""Raises and resolves alerts from four deterministic rules (decision D22).

Usage (from the pipelines folder, after the ETL and the anomaly detection):
    uv run python -m ooad_pipelines.alerts                          # evaluate now, store
    uv run python -m ooad_pipelines.alerts --dry-run                # evaluate, store nothing
    uv run python -m ooad_pipelines.alerts --as-of 2026-12-01T00:00:00Z

The rules are SQL files in analytics/sql/alerts/ (docs/alerts.md). Each occurrence of a
condition has a key, unique per rule, so a second run raises nothing new:

- Event rules (EQUIPMENT_ANOMALY, BUDGET_OVERRUN): the key names the occurrence (equipment and
  episode start, vessel and month). An anomaly alert is resolved by the rule once readings show
  the episode ended; a budget alert stays open until someone resolves it.
- State rules (MAINTENANCE_OVERDUE, EQUIPMENT_FAILED): one open alert per order or equipment
  while the condition holds; the rule resolves it when the condition is gone. If it comes back,
  a new alert is raised with the next key (#2, #3, ...).

Alerts acknowledged or resolved by a user are never changed here. Nothing is deleted.
"""

import argparse
import json
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from ooad_pipelines.kpi import to_psycopg
from ooad_pipelines.settings import REPO_ROOT, DatabaseSettings

ALERT_SQL = REPO_ROOT / "analytics" / "sql" / "alerts"


@dataclass(frozen=True)
class RuleSettings:
    """Thresholds chosen for this simulated project, not industry values (docs/alerts.md)."""

    lookback_days: int = 90  # anomaly episodes whose last flag is this recent
    episode_gap_hours: int = 48  # flags closer than this form one episode
    budget_months: int = 3  # closed months checked for overruns
    budget_warning_pct: Decimal = Decimal("10")  # over budget by more than this: warning
    budget_critical_pct: Decimal = Decimal("25")  # ... and by more than this: critical


@dataclass
class Candidate:
    """An occurrence a rule found: `key` names it, `active` says the condition still holds."""

    key: str
    severity: str
    title: str
    message: str
    triggered_at: datetime
    vessel_id: int | None
    equipment_id: int | None
    context: dict[str, Any]
    active: bool = True
    ended_at: datetime | None = None  # when an event that is over ended (anomaly episodes)


@dataclass
class RuleOutcome:
    rule: str
    found: int = 0
    raised: int = 0
    resolved: int = 0
    open_after: int = 0


@dataclass
class AlertsOutcome:
    as_of: datetime
    dry_run: bool
    rules: list[RuleOutcome] = field(default_factory=list)

    @property
    def raised(self) -> int:
        return sum(rule.raised for rule in self.rules)

    @property
    def resolved(self) -> int:
        return sum(rule.resolved for rule in self.rules)


def _rows(connection: psycopg.Connection, name: str, params: dict) -> list[dict]:
    query = to_psycopg((ALERT_SQL / f"{name}.sql").read_text(encoding="utf-8"))
    with connection.cursor(row_factory=dict_row) as cursor:
        return cursor.execute(query, params).fetchall()


def _iso(moment: datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%MZ")


def _midnight(day: date) -> datetime:
    return datetime.combine(day, time.min, tzinfo=UTC)


# --- rules: each turns the rows of its SQL file into candidates ---------------------------


def anomaly_candidates(connection, as_of: datetime, rules: RuleSettings) -> list[Candidate]:
    params = {
        "as_of": as_of,
        "lookback_days": rules.lookback_days,
        "gap_hours": rules.episode_gap_hours,
    }
    found = []
    for row in _rows(connection, "equipment_anomaly", params):
        drift = row["drift_flags"] > 0
        if drift and row["criticality"] == "critical":
            severity = "critical"
        else:
            severity = "warning" if drift else "info"
        kind = "slow drift" if drift else "spikes"
        sensors = row["sensors"].replace(",", ", ")
        found.append(
            Candidate(
                key=f"{row['equipment_code']}@{_iso(row['first_flag'])}",
                severity=severity,
                title=f"Sensor anomaly on {row['equipment_code']}: {kind} in {sensors}",
                message=(
                    f"{row['flags']} readings of {row['equipment_name']} "
                    f"({row['criticality']} criticality) were flagged by the statistical "
                    f"detector from {_iso(row['first_flag'])} to {_iso(row['last_flag'])}, "
                    f"{row['drift_flags']} of them as drift. Check the equipment page."
                ),
                triggered_at=row["first_flag"],
                vessel_id=row["vessel_id"],
                equipment_id=row["equipment_id"],
                context={
                    "equipment_code": row["equipment_code"],
                    "vessel_code": row["vessel_code"],
                    "first_flag": _iso(row["first_flag"]),
                    "last_flag": _iso(row["last_flag"]),
                    "flags": row["flags"],
                    "drift_flags": row["drift_flags"],
                    "sensors": row["sensors"].split(","),
                    "max_score": str(row["max_score"]),
                },
                active=not row["ended"],
                ended_at=row["last_flag"] + timedelta(hours=rules.episode_gap_hours),
            )
        )
    return found


def overdue_candidates(connection, as_of: datetime, rules: RuleSettings) -> list[Candidate]:
    found = []
    for row in _rows(connection, "maintenance_overdue", {"as_of": as_of}):
        days = (as_of.date() - row["due_date"]).days
        found.append(
            Candidate(
                key=row["order_code"],
                severity="critical" if row["priority"] == "critical" else "warning",
                title=f"Maintenance order {row['order_code']} is overdue",
                message=(
                    f"{row['title']} on {row['equipment_code']} ({row['priority']} priority, "
                    f"{row['status'].replace('_', ' ')}) was due on {row['due_date']}."
                ),
                triggered_at=_midnight(row["due_date"] + timedelta(days=1)),
                vessel_id=row["vessel_id"],
                equipment_id=row["equipment_id"],
                context={
                    "order_code": row["order_code"],
                    "equipment_code": row["equipment_code"],
                    "vessel_code": row["vessel_code"],
                    "due_date": row["due_date"].isoformat(),
                    "priority": row["priority"],
                    "days_overdue_at_raise": days,
                },
            )
        )
    return found


def budget_candidates(connection, as_of: datetime, rules: RuleSettings) -> list[Candidate]:
    params = {
        "as_of": as_of,
        "months": rules.budget_months,
        "threshold_pct": rules.budget_warning_pct,
    }
    found = []
    for row in _rows(connection, "budget_overrun", params):
        month = row["month"]
        label = month.strftime("%B %Y")
        found.append(
            Candidate(
                key=f"{row['vessel_code']}@{month:%Y-%m}",
                severity="critical"
                if row["variance_pct"] > rules.budget_critical_pct
                else "warning",
                title=f"{row['vessel_code']} over budget in {label}: +{row['variance_pct']}%",
                message=(
                    f"Operating cost of {row['vessel_code']} in {label} was "
                    f"{row['actual_usd']:,.2f} USD against a budget of {row['budget_usd']:,.2f} "
                    f"USD (simulated data)."
                ),
                triggered_at=_midnight((month.replace(day=28) + timedelta(days=4)).replace(day=1)),
                vessel_id=row["vessel_id"],
                equipment_id=None,
                context={
                    "vessel_code": row["vessel_code"],
                    "month": f"{month:%Y-%m}",
                    "actual_usd": str(row["actual_usd"]),
                    "budget_usd": str(row["budget_usd"]),
                    "variance_pct": str(row["variance_pct"]),
                },
            )
        )
    return found


def failed_candidates(connection, as_of: datetime, rules: RuleSettings) -> list[Candidate]:
    return [
        Candidate(
            key=row["equipment_code"],
            severity="critical",
            title=f"{row['equipment_code']} is out of service (failed)",
            message=(
                f"{row['equipment_name']} on {row['vessel_code']} ({row['criticality']} "
                f"criticality) has status failed."
            ),
            triggered_at=as_of,  # the equipment table keeps no history of status changes
            vessel_id=row["vessel_id"],
            equipment_id=row["equipment_id"],
            context={"equipment_code": row["equipment_code"], "vessel_code": row["vessel_code"]},
        )
        for row in _rows(connection, "equipment_failed", {})
    ]


Rule = Callable[[psycopg.Connection, datetime, RuleSettings], list[Candidate]]
EVENT_RULES: dict[str, Rule] = {
    "EQUIPMENT_ANOMALY": anomaly_candidates,
    "BUDGET_OVERRUN": budget_candidates,
}
STATE_RULES: dict[str, Rule] = {
    "MAINTENANCE_OVERDUE": overdue_candidates,
    "EQUIPMENT_FAILED": failed_candidates,
}

INSERT_SQL = """
INSERT INTO alerts (rule_code, dedup_key, severity, vessel_id, equipment_id, title, message,
                    triggered_at, resolved_at, context)
VALUES (%(rule)s, %(key)s, %(severity)s, %(vessel_id)s, %(equipment_id)s, %(title)s,
        %(message)s, %(triggered_at)s, %(resolved_at)s, %(context)s)
ON CONFLICT (rule_code, dedup_key) DO NOTHING
"""
# Only alerts nobody has handled: an acknowledged or user-resolved alert is left as it is.
AUTO_RESOLVE_SQL = """
UPDATE alerts SET resolved_at = GREATEST(%(at)s, triggered_at),
                  context = context || '{"resolved_by_rule": true}'::jsonb
WHERE id = %(id)s AND resolved_at IS NULL AND acknowledged_at IS NULL
"""


def _existing(connection, rule: str) -> list[dict]:
    with connection.cursor(row_factory=dict_row) as cursor:
        return cursor.execute(
            "SELECT id, dedup_key, resolved_at, acknowledged_at FROM alerts WHERE rule_code = %s",
            (rule,),
        ).fetchall()


def _insert(connection, rule: str, candidate: Candidate, key: str, resolved_at) -> int:
    cursor = connection.execute(
        INSERT_SQL,
        {
            "rule": rule,
            "key": key,
            "severity": candidate.severity,
            "vessel_id": candidate.vessel_id,
            "equipment_id": candidate.equipment_id,
            "title": candidate.title[:200],
            "message": candidate.message,
            "triggered_at": candidate.triggered_at,
            "resolved_at": resolved_at,
            "context": Jsonb(
                {**candidate.context, "resolved_by_rule": True}
                if resolved_at
                else candidate.context
            ),
        },
    )
    return cursor.rowcount


def _resolve(connection, alert_id: int, at: datetime) -> int:
    return connection.execute(AUTO_RESOLVE_SQL, {"id": alert_id, "at": at}).rowcount


def _apply_event_rule(connection, rule, candidates, outcome: RuleOutcome) -> None:
    existing = {row["dedup_key"]: row for row in _existing(connection, rule)}
    for candidate in candidates:
        ended = None if candidate.active else candidate.ended_at
        row = existing.get(candidate.key)
        if row is None:
            outcome.raised += _insert(connection, rule, candidate, candidate.key, ended)
        elif ended is not None and row["resolved_at"] is None:
            outcome.resolved += _resolve(connection, row["id"], ended)


def _apply_state_rule(connection, rule, candidates, as_of: datetime, outcome: RuleOutcome) -> None:
    rows = _existing(connection, rule)
    entity = lambda key: key.split("#")[0]  # noqa: E731 - "MO-2026-0042#2" -> "MO-2026-0042"
    open_by_entity = {entity(r["dedup_key"]): r for r in rows if r["resolved_at"] is None}
    count_by_entity: dict[str, int] = {}
    for row in rows:
        count_by_entity[entity(row["dedup_key"])] = (
            count_by_entity.get(entity(row["dedup_key"]), 0) + 1
        )
    active = {candidate.key for candidate in candidates}
    for name, row in open_by_entity.items():
        if name not in active:  # the condition is gone
            outcome.resolved += _resolve(connection, row["id"], as_of)
    for candidate in candidates:
        if candidate.key in open_by_entity:
            continue
        previous = count_by_entity.get(candidate.key, 0)
        key = candidate.key if previous == 0 else f"{candidate.key}#{previous + 1}"
        outcome.raised += _insert(connection, rule, candidate, key, None)


def run_alerts(
    *,
    as_of: datetime | None = None,
    dry_run: bool = False,
    settings: DatabaseSettings | None = None,
    rules: RuleSettings | None = None,
) -> AlertsOutcome:
    settings = settings or DatabaseSettings()
    rules = rules or RuleSettings()
    as_of = (as_of or datetime.now(UTC)).astimezone(UTC)
    outcome = AlertsOutcome(as_of=as_of, dry_run=dry_run)
    with psycopg.connect(**settings.connect_kwargs()) as connection:
        with connection.transaction(force_rollback=dry_run):
            for rule, evaluate in {**EVENT_RULES, **STATE_RULES}.items():
                candidates = evaluate(connection, as_of, rules)
                result = RuleOutcome(rule=rule, found=len(candidates))
                if rule in EVENT_RULES:
                    _apply_event_rule(connection, rule, candidates, result)
                else:
                    _apply_state_rule(connection, rule, candidates, as_of, result)
                result.open_after = connection.execute(
                    "SELECT count(*) FROM alerts WHERE rule_code = %s AND resolved_at IS NULL",
                    (rule,),
                ).fetchone()[0]
                outcome.rules.append(result)
    return outcome


def _parse_moment(text: str) -> datetime:
    moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--as-of", type=_parse_moment, help="Evaluate at this moment (UTC)")
    parser.add_argument("--dry-run", action="store_true", help="Evaluate and roll back")
    parser.add_argument("--json", type=Path, help="Also write the summary to this file")
    args = parser.parse_args(argv)
    outcome = run_alerts(as_of=args.as_of, dry_run=args.dry_run)
    print(
        f"Alerts as of {_iso(outcome.as_of)}{' (dry run, nothing stored)' if args.dry_run else ''}"
    )
    print(f"{'Rule':<22}{'Found':>7}{'Raised':>8}{'Resolved':>10}{'Open':>7}")
    for rule in outcome.rules:
        print(
            f"{rule.rule:<22}{rule.found:>7}{rule.raised:>8}{rule.resolved:>10}{rule.open_after:>7}"
        )
    print(f"Raised {outcome.raised}, resolved {outcome.resolved}. Simulated data.")
    if args.json:
        payload = {
            "as_of": _iso(outcome.as_of),
            "dry_run": outcome.dry_run,
            "rules": [rule.__dict__ for rule in outcome.rules],
        }
        args.json.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
