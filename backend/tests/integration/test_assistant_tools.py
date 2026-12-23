"""The assistant's read-only tools against the real schema (ADR-0012, D18).

The tools must return exactly what the API returns for the same period, refuse what the
user's role may not see, refuse anything that is not a listed tool with valid arguments, and
be unable to write even when a tool's code tries to.
"""

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.modules.assistant.tools import (
    TOOLS,
    NoArgs,
    Tool,
    ToolRefusedError,
    available_tools,
    run_tool,
)
from app.modules.auth.models import User
from tests.integration.test_dashboard_api import EMAIL, PASSWORD, SEED, YEAR, _headers

pytestmark = pytest.mark.integration

ANOMALY = """
INSERT INTO equipment_anomalies (reading_id, equipment_id, recorded_at, kind, sensor, value,
                                 baseline, score, detector_version)
SELECT r.id, r.equipment_id, r.recorded_at, 'drift', 'temperature', 92.40, 80.10, 2.30,
       'robust-z-1'
FROM equipment_readings r JOIN equipment e ON e.id = r.equipment_id
WHERE e.code = 'SIM-AHTS-01-ME1' AND r.recorded_at = '2026-09-02T10:00Z'
"""


def seed(db: Session) -> None:
    """The dashboard test data, one anomaly flag and the demo accounts (rolled back later)."""
    from app.cli import create_demo_users

    for statement in [*SEED.split(";"), ANOMALY]:
        if statement.strip():
            db.execute(text(statement))
    create_demo_users(db, PASSWORD)
    db.commit()


@pytest.fixture
def data(db: Session) -> None:
    seed(db)


def user(db: Session, role: str) -> User:
    return db.scalar(select(User).where(User.email == EMAIL[role]))


def run(db: Session, role: str, name: str, **arguments):
    """Run one tool in its own savepoint, like one request, and undo it afterwards."""
    savepoint = db.begin_nested()
    try:
        return run_tool(db, user(db, role), name, arguments)
    finally:
        savepoint.rollback()


def test_kpis_equal_the_dashboard(client: TestClient, db: Session, data) -> None:
    api = client.get(
        "/api/v1/dashboard/kpis", params=YEAR, headers=_headers(client, "Administrator")
    ).json()

    result = run(db, "Administrator", "get_kpis", start="2026-01-01", end="2027-01-01")

    for card in api["cards"]:
        assert result.data["kpis"][card["key"]]["value"] == card["value"], card["key"]
    assert result.data["overdue_orders_at_period_end"] == api["overdue_orders"]
    assert result.citation.as_dict() == {
        "tool": "get_kpis",
        "source": "KPI reference queries (analytics/sql/kpi), the same as the dashboard",
        "period_start": "2026-01-01",
        "period_end": "2027-01-01",
    }
    assert result.arguments == {"start": "2026-01-01", "end": "2027-01-01"}


def test_fuel_and_costs_by_vessel_equal_the_vessel_table(
    client: TestClient, db: Session, data
) -> None:
    api = client.get(
        "/api/v1/dashboard/vessels", params=YEAR, headers=_headers(client, "Administrator")
    ).json()
    rows = {row["vessel_code"]: row for row in api["vessels"]}

    fuel = run(db, "Administrator", "fuel_by_vessel", start="2026-01-01", end="2027-01-01")
    costs = run(db, "Administrator", "cost_vs_budget", start="2026-01-01", end="2027-01-01")

    for row in fuel.data["vessels"]:
        assert row["fuel_consumed_m3"] == rows[row["vessel_code"]]["fuel_consumed_m3"]
    assert [row["vessel_code"] for row in fuel.data["vessels"]] == ["SIM-AHTS-01", "SIM-PSV-01"]
    for row in costs.data["vessels"]:
        api_row = rows[row["vessel_code"]]
        assert row["budget_variance_pct"] == api_row["budget_variance_pct"]
        assert row["total_operating_cost_usd"] == api_row["total_operating_cost_usd"]
    over = {row["vessel_code"]: row["over_budget"] for row in costs.data["vessels"]}
    assert over == {"SIM-PSV-01": True, "SIM-AHTS-01": False}  # 300k vs 280k; 351.5k vs 360k
    assert Decimal(costs.data["fleet"]["budget_usd"]) == Decimal("640000.00")
    assert (costs.data["over_budget_count"], costs.data["over_budget_vessels"]) == (
        1,
        ["SIM-PSV-01"],
    )


def test_a_viewer_gets_no_cost_tool_and_restricted_cost_kpis(db: Session, data) -> None:
    viewer = user(db, "Viewer")
    assert "cost_vs_budget" not in {tool.name for tool in available_tools(viewer)}
    with pytest.raises(ToolRefusedError) as refused:
        run(db, "Viewer", "cost_vs_budget")
    assert refused.value.code == "forbidden"

    kpis = run(db, "Viewer", "get_kpis", start="2026-01-01", end="2027-01-01").data["kpis"]
    assert kpis["total_operating_cost"] == {
        "label": kpis["total_operating_cost"]["label"],
        "value": None,
        "unit": "USD",
        "restricted": True,
    }
    assert kpis["fleet_utilization"]["restricted"] is False


@pytest.mark.parametrize(
    ("name", "arguments", "code"),
    [
        ("run_sql", {"query": "SELECT * FROM users"}, "unknown_tool"),
        ("execute", {}, "unknown_tool"),
        ("get_kpis", {"sql": "DROP TABLE vessels"}, "invalid_arguments"),
        ("get_kpis", {"vessel_code": "SIM-PSV-01'; DROP TABLE vessels;--"}, "invalid_arguments"),
        ("get_kpis", {"start": "2026-06-01", "end": "2026-01-01"}, "invalid_arguments"),
        ("get_kpis", {"vessel_code": "SIM-PSV-77"}, "not_found"),
        ("equipment_anomalies", {"equipment_code": "SIM-PSV-01-XX9"}, "not_found"),
        ("equipment_anomalies", {}, "invalid_arguments"),
    ],
)
def test_bad_calls_are_refused_before_reaching_the_data(
    db: Session, data, name, arguments, code
) -> None:
    with pytest.raises(ToolRefusedError) as refused:
        run(db, "Administrator", name, **arguments)
    assert refused.value.code == code
    assert db.scalar(text("SELECT count(*) FROM vessels")) == 2


def test_a_tool_that_tries_to_write_is_stopped(db: Session, data) -> None:
    def rogue(session: Session, _user: User, _args: NoArgs):
        session.execute(text("UPDATE vessels SET status = 'retired'"))
        return {}, None

    tools = {"rogue": Tool("rogue", "tries to write", "vessels:read", NoArgs, rogue)}
    savepoint = db.begin_nested()
    with pytest.raises(ToolRefusedError) as refused:
        run_tool(db, user(db, "Administrator"), "rogue", {}, tools)
    savepoint.rollback()
    assert refused.value.code == "read_only_violation"
    assert db.scalar(text("SELECT count(*) FROM vessels WHERE status = 'retired'")) == 0


def test_overdue_orders_and_anomalies(client: TestClient, db: Session, data) -> None:
    api = client.get(
        "/api/v1/maintenance/orders",
        params={"overdue": "true"},
        headers=_headers(client, "Administrator"),
    ).json()

    overdue = run(db, "Administrator", "overdue_orders")
    flags = run(
        db,
        "Viewer",
        "equipment_anomalies",
        equipment_code="SIM-AHTS-01-ME1",
        start="2026-08-01",
        end="2026-10-01",
    )

    assert overdue.data["overdue_orders"] == api["total"] == 1
    assert overdue.data["orders"][0]["code"] == "SIM-MO-00004"
    assert overdue.citation.as_of is not None
    assert flags.data["flagged_readings"] == 1
    assert flags.data["by_kind"] == {"spike": 0, "drift": 1}
    assert flags.data["anomalies"][0]["value"] == "92.40"
    assert flags.data["window_days"] == 61
    assert flags.data["readings_in_window"] is True
    assert flags.data["latest_reading_at"].startswith("2026-09-02T10:00")
    assert "injected_anomaly" not in flags.for_model()

    empty = run(
        db,
        "Viewer",
        "equipment_anomalies",
        equipment_code="SIM-AHTS-01-ME1",
        start="2026-12-01",
        end="2026-12-23",
    )
    assert empty.data["readings_in_window"] is False
    assert empty.data["note"].startswith("No readings in this window")


def test_list_vessels_and_the_specs_the_model_sees(db: Session, data) -> None:
    result = run(db, "Viewer", "list_vessels")
    assert result.data["vessels"] == 2
    assert {vessel["code"] for vessel in result.data["fleet"]} == {"SIM-PSV-01", "SIM-AHTS-01"}
    admin_tools = {tool.name for tool in available_tools(user(db, "Administrator"))}
    assert admin_tools == set(TOOLS)
