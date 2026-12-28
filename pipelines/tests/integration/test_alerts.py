"""The alert command on the loaded test database: what each rule raises, that a second run
raises nothing, how state rules resolve and raise again, and what it never touches."""

from datetime import UTC, datetime, timedelta

import psycopg
import pytest

from ooad_pipelines.alerts import RuleSettings, run_alerts
from ooad_pipelines.anomalies import run_anomalies
from ooad_pipelines.kpi import KPI_SQL, run_query

pytestmark = pytest.mark.integration

AS_OF = datetime(2026, 12, 1, tzinfo=UTC)  # the moment the simulated export was taken


def _sql(settings, query: str, params: tuple = ()) -> list[tuple]:
    """Runs one statement and commits; returns the rows of a SELECT."""
    with psycopg.connect(**settings.connect_kwargs()) as connection:
        cursor = connection.execute(query, params)
        return cursor.fetchall() if cursor.description else []


def _by_rule(outcome) -> dict:
    return {rule.rule: rule for rule in outcome.rules}


@pytest.fixture(scope="module")
def first(loaded, etl_settings, tmp_path_factory):
    _sql(etl_settings, "DELETE FROM alerts")
    run_anomalies(tmp_path_factory.mktemp("anomalies"), settings=etl_settings)
    return run_alerts(as_of=AS_OF, settings=etl_settings)


def test_every_rule_raises_alerts_on_the_simulated_data(first, etl_settings) -> None:
    rules = _by_rule(first)
    assert set(rules) == {
        "EQUIPMENT_ANOMALY",
        "BUDGET_OVERRUN",
        "MAINTENANCE_OVERDUE",
        "EQUIPMENT_FAILED",
    }
    for rule in rules.values():
        assert rule.found > 0 and rule.raised == rule.found, rule
    stored = _sql(etl_settings, "SELECT count(*) FROM alerts")[0][0]
    assert stored == first.raised


def test_overdue_alerts_match_the_overdue_kpi(first, etl_settings) -> None:
    with psycopg.connect(**etl_settings.connect_kwargs()) as connection:
        kpi = run_query(
            connection,
            KPI_SQL / "overdue_orders.sql",
            {"as_of": AS_OF.date(), "vessel_code": None},
        )
    assert _by_rule(first)["MAINTENANCE_OVERDUE"].open_after == kpi["overdue_orders"]


def test_budget_alerts_follow_the_thresholds(first, etl_settings) -> None:
    rows = _sql(
        etl_settings,
        "SELECT severity, (context->>'variance_pct')::numeric, context->>'month' FROM alerts "
        "WHERE rule_code = 'BUDGET_OVERRUN'",
    )
    rules = RuleSettings()
    assert {month for _, _, month in rows} <= {"2026-09", "2026-10", "2026-11"}
    for severity, variance, _ in rows:
        assert variance > rules.budget_warning_pct
        assert severity == ("critical" if variance > rules.budget_critical_pct else "warning")


def test_anomaly_episodes_end_only_with_evidence(first, etl_settings) -> None:
    rows = _sql(
        etl_settings,
        "SELECT a.resolved_at, (a.context->>'last_flag')::timestamptz, a.severity, e.criticality,"
        " (a.context->>'drift_flags')::int FROM alerts a JOIN equipment e ON e.id = a.equipment_id"
        " WHERE a.rule_code = 'EQUIPMENT_ANOMALY'",
    )
    gap = timedelta(hours=RuleSettings().episode_gap_hours)
    resolved = [row for row in rows if row[0] is not None]
    still_open = [row for row in rows if row[0] is None]
    assert resolved and still_open
    assert all(row[0] == row[1] + gap for row in resolved)  # resolved when the episode ended
    # Still open: no reading after the quiet gap, e.g. the episode is recent or the data
    # of that equipment stops (a laid-up vessel). Nothing shows the episode is over.
    evidence = _sql(
        etl_settings,
        "SELECT count(*) FROM alerts a WHERE a.rule_code = 'EQUIPMENT_ANOMALY' "
        "AND a.resolved_at IS NULL AND EXISTS (SELECT 1 FROM equipment_readings r "
        "WHERE r.equipment_id = a.equipment_id AND r.recorded_at <= %s AND r.recorded_at > "
        "(a.context->>'last_flag')::timestamptz + %s)",
        (AS_OF, gap),
    )
    assert evidence == [(0,)]
    for _, _, severity, criticality, drift in rows:
        expected = "info" if drift == 0 else "critical" if criticality == "critical" else "warning"
        assert severity == expected


def test_a_second_run_raises_nothing(first, etl_settings) -> None:
    again = run_alerts(as_of=AS_OF, settings=etl_settings)
    assert again.raised == 0 and again.resolved == 0
    assert [r.open_after for r in again.rules] == [r.open_after for r in first.rules]


def test_a_dry_run_stores_nothing(first, etl_settings) -> None:
    before = _sql(etl_settings, "SELECT count(*), count(resolved_at) FROM alerts")[0]
    later = run_alerts(as_of=AS_OF + timedelta(days=60), dry_run=True, settings=etl_settings)
    assert later.raised > 0  # new months and episodes would be raised, but nothing is kept
    assert _sql(etl_settings, "SELECT count(*), count(resolved_at) FROM alerts")[0] == before


def test_state_rule_resolves_and_raises_again_with_a_new_key(first, etl_settings) -> None:
    order, due = _sql(
        etl_settings,
        "SELECT context->>'order_code', (context->>'due_date')::date FROM alerts "
        "WHERE rule_code = 'MAINTENANCE_OVERDUE' AND acknowledged_at IS NULL ORDER BY 1 LIMIT 1",
    )[0]
    _sql(etl_settings, "UPDATE maintenance_orders SET due_date = %s WHERE code = %s",
         (AS_OF.date() + timedelta(days=30), order))  # fmt: skip
    resolved = run_alerts(as_of=AS_OF, settings=etl_settings)
    assert _by_rule(resolved)["MAINTENANCE_OVERDUE"].resolved == 1
    keys = _sql(etl_settings, "SELECT dedup_key, resolved_at FROM alerts WHERE dedup_key LIKE %s",
                (f"{order}%",))  # fmt: skip
    assert keys == [(order, AS_OF)]

    _sql(etl_settings, "UPDATE maintenance_orders SET due_date = %s WHERE code = %s", (due, order))
    raised = run_alerts(as_of=AS_OF, settings=etl_settings)
    assert _by_rule(raised)["MAINTENANCE_OVERDUE"].raised == 1
    keys = _sql(etl_settings, "SELECT dedup_key FROM alerts WHERE dedup_key LIKE %s ORDER BY 1",
                (f"{order}%",))  # fmt: skip
    assert keys == [(order,), (f"{order}#2",)]


def test_alerts_handled_by_a_user_are_left_alone(first, etl_settings) -> None:
    alert_id, equipment = _sql(
        etl_settings,
        "SELECT id, equipment_id FROM alerts WHERE rule_code = 'EQUIPMENT_FAILED' "
        "AND resolved_at IS NULL",
    )[0]
    _sql(etl_settings, "UPDATE alerts SET acknowledged_at = %s WHERE id = %s", (AS_OF, alert_id))
    _sql(etl_settings, "UPDATE equipment SET status = 'operational' WHERE id = %s", (equipment,))
    try:
        outcome = run_alerts(as_of=AS_OF, settings=etl_settings)
        assert _by_rule(outcome)["EQUIPMENT_FAILED"].resolved == 0
        assert _sql(etl_settings, "SELECT resolved_at FROM alerts WHERE id = %s", (alert_id,)) == [
            (None,)
        ]
    finally:
        _sql(etl_settings, "UPDATE equipment SET status = 'failed' WHERE id = %s", (equipment,))


def test_the_api_role_can_update_but_not_insert_or_delete(first, etl_settings) -> None:
    with psycopg.connect(**etl_settings.connect_kwargs()) as connection:
        connection.execute("SET ROLE ooad_api")
        connection.execute("UPDATE alerts SET acknowledged_at = acknowledged_at")
        for statement in ("DELETE FROM alerts", "INSERT INTO alerts DEFAULT VALUES"):
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                with connection.transaction():
                    connection.execute(statement)
