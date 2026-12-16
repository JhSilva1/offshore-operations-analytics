"""Dashboard endpoints against the real schema: the API must return exactly what the reference
SQL returns (requirement RNF09), hide costs from roles without costs:read, and work with the
rights of the API's database role (ooad_api).

A small simulated dataset is inserted inside the test transaction and rolled back afterwards.
The formulas themselves are checked against the full generated dataset in
pipelines/tests/integration/test_kpi_reference.py.
"""

from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.cli import DEMO_USERS, create_demo_users
from app.domain.kpi import CARDS
from app.modules.dashboard import repository

pytestmark = pytest.mark.integration

PASSWORD = "demo password 2026"
EMAIL = {role: email for email, _, role in DEMO_USERS}
YEAR = {"start": "2026-01-01", "end": "2027-01-01"}

SEED = """
INSERT INTO vessels (code, name, vessel_type_id, status, deadweight_t, fuel_capacity_m3,
                     crew_capacity, build_year, home_port)
SELECT v.code, v.name, t.id, v.status, 4000, 900, 20, 2015, 'Base Alfa (fictitious)'
FROM (VALUES ('SIM-PSV-01', 'Test Petrel', 'PSV', 'operating'),
             ('SIM-AHTS-01', 'Test Gannet', 'AHTS', 'standby')) AS v(code, name, type, status)
JOIN vessel_types t ON t.code = v.type;

INSERT INTO equipment (code, vessel_id, equipment_type_id, name, manufacturer, installed_on,
                       criticality)
SELECT e.code, v.id, t.id, 'Main engine 1', 'Nordvik Marine Works', '2015-01-01', 'critical'
FROM (VALUES ('SIM-PSV-01-ME1', 'SIM-PSV-01'),
             ('SIM-AHTS-01-ME1', 'SIM-AHTS-01')) AS e(code, vessel)
JOIN vessels v ON v.code = e.vessel
JOIN equipment_types t ON t.code = 'MAIN_ENGINE';

INSERT INTO missions (code, vessel_id, mission_type_id, status, planned_start, planned_end,
                      actual_start, actual_end, estimated_cost_usd, actual_cost_usd,
                      origin, destination)
SELECT m.code, v.id, t.id, m.status, m.ps::timestamptz, m.pe::timestamptz,
       m.ast::timestamptz, m.aen::timestamptz, 50000, m.cost, 'Base Alfa', 'Unit SS-01'
FROM (VALUES
  ('SIM-MS-0001', 'SIM-PSV-01', 'SUPPLY', 'completed', '2026-01-05T06:00Z', '2026-01-15T06:00Z',
   '2026-01-05T08:00Z', '2026-01-15T12:00Z', 52000.00),
  ('SIM-MS-0002', 'SIM-AHTS-01', 'TOWING', 'completed', '2026-02-01T06:00Z', '2026-02-11T06:00Z',
   '2026-02-01T06:00Z', '2026-02-11T06:00Z', 48000.00),
  ('SIM-MS-0003', 'SIM-AHTS-01', 'TOWING', 'in_progress', '2026-12-20T06:00Z', '2027-01-05T06:00Z',
   '2026-12-20T07:00Z', NULL, NULL)
) AS m(code, vessel, type, status, ps, pe, ast, aen, cost)
JOIN vessels v ON v.code = m.vessel
JOIN mission_types t ON t.code = m.type;

INSERT INTO fuel_records (vessel_id, record_date, operating_mode, operating_hours,
                          fuel_consumed_m3, fuel_price_usd_per_m3)
SELECT v.id, f.day::date, f.mode, f.hours, f.m3, 700
FROM (VALUES ('SIM-PSV-01', '2026-01-06', 'dp_operation', 24, 10.500),
             ('SIM-PSV-01', '2026-01-20', 'port', 24, 0.800),
             ('SIM-AHTS-01', '2026-02-03', 'transit', 10, 9.100),
             ('SIM-AHTS-01', '2026-02-03', 'dp_operation', 14, 10.200))
     AS f(vessel, day, mode, hours, m3)
JOIN vessels v ON v.code = f.vessel;

INSERT INTO equipment_readings (equipment_id, recorded_at, temperature_c, pressure_bar,
                                vibration_mm_s, operating_hours)
SELECT e.id, r.at::timestamptz, 80, 4, 3, r.hours
FROM (VALUES ('SIM-PSV-01-ME1', '2026-01-02T10:00Z', 1000.0),
             ('SIM-PSV-01-ME1', '2026-06-02T10:00Z', 1900.0),
             ('SIM-AHTS-01-ME1', '2026-02-02T10:00Z', 500.0),
             ('SIM-AHTS-01-ME1', '2026-09-02T10:00Z', 1100.0)) AS r(code, at, hours)
JOIN equipment e ON e.code = r.code;

INSERT INTO maintenance_orders (code, equipment_id, maintenance_type_id, priority, status, title,
                                failure_mode, opened_at, due_date, started_at, completed_at,
                                downtime_hours, labor_cost, parts_cost)
SELECT o.code, e.id, t.id, o.priority, o.status, 'Test order', o.failure,
       o.opened::timestamptz, o.due::date, o.started::timestamptz, o.done::timestamptz,
       o.downtime, 500, 1000
FROM (VALUES
  ('SIM-MO-00001', 'SIM-PSV-01-ME1', 'CORRECTIVE', 'critical', 'completed', 'Bearing wear',
   '2026-03-01T10:00Z', '2026-03-03', '2026-03-01T11:00Z', '2026-03-01T21:00Z', 10.0),
  ('SIM-MO-00002', 'SIM-AHTS-01-ME1', 'CORRECTIVE', 'critical', 'completed',
   'Fuel injector failure',
   '2026-04-01T10:00Z', '2026-04-03', '2026-04-01T11:00Z', '2026-04-02T07:00Z', 20.0),
  ('SIM-MO-00003', 'SIM-PSV-01-ME1', 'PREVENTIVE', 'high', 'completed', NULL,
   '2026-05-01T08:00Z', '2026-05-15', '2026-05-10T08:00Z', '2026-05-10T12:00Z', 4.0),
  ('SIM-MO-00004', 'SIM-AHTS-01-ME1', 'PREVENTIVE', 'high', 'open', NULL,
   '2026-06-01T08:00Z', '2026-06-15', NULL, NULL, NULL)
) AS o(code, equipment, type, priority, status, failure, opened, due, started, done, downtime)
JOIN equipment e ON e.code = o.equipment
JOIN maintenance_types t ON t.code = o.type;

INSERT INTO operational_costs (vessel_id, cost_category_id, cost_center, incurred_on, amount,
                               description, source)
SELECT v.id, c.id, k.center, k.day::date, k.amount, 'Test line', 'generated'
FROM (VALUES ('SIM-PSV-01', 'CREW', 'CC-PSV', '2026-01-31', 300000.00),
             ('SIM-AHTS-01', 'CREW', 'CC-AHTS', '2026-02-28', 350000.00),
             ('SIM-AHTS-01', 'MAINTENANCE', 'CC-AHTS', '2026-04-02', 1500.00),
             (NULL, 'OPERATIONS', 'CC-HQ', '2026-01-31', 25000.00))
     AS k(vessel, category, center, day, amount)
LEFT JOIN vessels v ON v.code = k.vessel
JOIN cost_categories c ON c.code = k.category;

INSERT INTO cost_budgets (vessel_id, cost_category_id, budget_month, amount)
SELECT v.id, c.id, b.month::date, b.amount
FROM (VALUES ('SIM-PSV-01', 'CREW', '2026-01-01', 280000.00),
             ('SIM-AHTS-01', 'CREW', '2026-02-01', 360000.00)) AS b(vessel, category, month, amount)
JOIN vessels v ON v.code = b.vessel
JOIN cost_categories c ON c.code = b.category;
"""


@pytest.fixture
def data(db: Session) -> None:
    for statement in SEED.split(";"):
        if statement.strip():
            db.execute(text(statement))
    create_demo_users(db, PASSWORD)
    db.commit()


def _headers(client: TestClient, role: str) -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/token", data={"username": EMAIL[role], "password": PASSWORD}
    )
    assert response.status_code == 200, response.text
    client.cookies.clear()
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _number(value: str | None) -> Decimal | None:
    return None if value is None else Decimal(value)


@pytest.mark.parametrize("vessel", [None, "SIM-AHTS-01"])
def test_every_card_equals_its_reference_query(client, data, db, vessel) -> None:
    params = {**YEAR, **({"vessel_code": vessel} if vessel else {})}
    response = client.get(
        "/api/v1/dashboard/kpis", params=params, headers=_headers(client, "Administrator")
    )
    assert response.status_code == 200, response.text
    cards = {card["key"]: card for card in response.json()["cards"]}
    for spec in CARDS:
        expected = repository.run_kpi(
            db,
            spec.query,
            period_start=date(2026, 1, 1),
            period_end=date(2027, 1, 1),
            vessel_code=vessel,
        )
        card = cards[spec.key]
        assert _number(card["value"]) == expected[spec.value_column], spec.key
        for column, value in card["details"].items():
            assert (Decimal(value) if isinstance(value, str) else value) == expected[column]


def test_known_values_of_the_small_dataset(client, data) -> None:
    body = client.get(
        "/api/v1/dashboard/kpis", params=YEAR, headers=_headers(client, "Administrator")
    ).json()
    cards = {card["key"]: card["value"] for card in body["cards"]}
    assert cards["fuel_consumption"] == "30.600"  # 10.5 + 0.8 + 9.1 + 10.2
    assert cards["total_operating_cost"] == "676500.00"  # every line, head office included
    assert cards["mtbf"] == "750.0"  # (900 + 600) run hours / 2 failures
    assert cards["mttr"] == "15.0"  # (10 + 20) / 2
    assert cards["maintenance_compliance"] == "50.0"  # 1 of 2 preventive orders on time
    assert body["overdue_orders"] == 1
    assert body["budget_months_complete"] is True


def test_viewer_sees_operations_but_not_costs(client, data) -> None:
    body = client.get(
        "/api/v1/dashboard/kpis", params=YEAR, headers=_headers(client, "Viewer")
    ).json()
    cards = {card["key"]: card for card in body["cards"]}
    for key in ("total_operating_cost", "budget_variance"):
        assert cards[key]["restricted"] is True
        assert cards[key]["value"] is None
        assert cards[key]["details"] == {}
    assert cards["fuel_consumption"]["value"] == "30.600"
    monthly = client.get(
        "/api/v1/dashboard/monthly", params=YEAR, headers=_headers(client, "Viewer")
    ).json()
    assert monthly["costs_restricted"] is True
    assert all(month["total_operating_cost_usd"] is None for month in monthly["months"])
    vessels = client.get(
        "/api/v1/dashboard/vessels", params=YEAR, headers=_headers(client, "Viewer")
    ).json()
    assert all(row["total_operating_cost_usd"] is None for row in vessels["vessels"])


@pytest.mark.parametrize("role", ["Operations Manager", "Maintenance Analyst", "Data Analyst"])
def test_other_roles_see_costs(client, data, role) -> None:
    body = client.get("/api/v1/dashboard/kpis", params=YEAR, headers=_headers(client, role)).json()
    assert not any(card["restricted"] for card in body["cards"])


def test_monthly_trend_adds_up_to_the_period(client, data) -> None:
    headers = _headers(client, "Administrator")
    monthly = client.get("/api/v1/dashboard/monthly", params=YEAR, headers=headers).json()
    assert len(monthly["months"]) == 12
    assert monthly["months"][0]["month"] == "2026-01-01"
    fuel = sum(Decimal(month["fuel_consumed_m3"]) for month in monthly["months"])
    assert fuel == Decimal("30.600")
    cost = sum(Decimal(month["total_operating_cost_usd"]) for month in monthly["months"])
    assert cost == Decimal("676500.00")
    february = monthly["months"][1]
    assert (february["actual_usd"], february["budget_usd"]) == ("350000.00", "360000.00")


def test_vessel_comparison_has_one_row_per_vessel(client, data, db) -> None:
    body = client.get(
        "/api/v1/dashboard/vessels", params=YEAR, headers=_headers(client, "Administrator")
    ).json()
    rows = {row["vessel_code"]: row for row in body["vessels"]}
    assert set(rows) == {"SIM-PSV-01", "SIM-AHTS-01"}
    expected = repository.run_kpi(
        db,
        "fuel_consumption",
        period_start=date(2026, 1, 1),
        period_end=date(2027, 1, 1),
        vessel_code="SIM-AHTS-01",
    )
    assert Decimal(rows["SIM-AHTS-01"]["fuel_consumed_m3"]) == expected["fuel_consumed_m3"]
    assert rows["SIM-AHTS-01"]["vessel_type"] == "AHTS"


def test_errors(client, data) -> None:
    headers = _headers(client, "Administrator")
    unknown = client.get(
        "/api/v1/dashboard/kpis", params={"vessel_code": "SIM-PSV-99"}, headers=headers
    )
    assert unknown.status_code == 404
    backwards = client.get(
        "/api/v1/dashboard/kpis",
        params={"start": "2026-05-01", "end": "2026-01-01"},
        headers=headers,
    )
    assert backwards.status_code == 422
    assert backwards.json() == {"detail": "end must be after start (end is exclusive)"}
    assert (
        client.get(
            "/api/v1/dashboard/kpis", params={"start": "not-a-date"}, headers=headers
        ).status_code
        == 422
    )
    assert client.get("/api/v1/dashboard/kpis").status_code == 401


def test_partial_months_are_flagged_for_the_budget(client, data) -> None:
    params = {"start": "2026-01-15", "end": "2026-03-01"}
    body = client.get(
        "/api/v1/dashboard/kpis", params=params, headers=_headers(client, "Administrator")
    ).json()
    assert body["budget_months_complete"] is False


def test_dashboard_works_with_the_api_database_role(client, data, db) -> None:
    headers = _headers(client, "Administrator")
    db.execute(text("SET LOCAL ROLE ooad_api"))  # from here on, only the API role's rights
    for path in ("kpis", "monthly", "vessels"):
        assert (
            client.get(f"/api/v1/dashboard/{path}", params=YEAR, headers=headers).status_code == 200
        )
