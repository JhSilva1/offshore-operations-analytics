"""Maintenance endpoints against the real schema: list and filters, detail, opening orders,
the status workflow, reliability, CSV export, permissions and audit records."""

import csv
import io
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.db.reference_queries import run_kpi, run_kpi_rows
from app.modules.audit.models import AuditLog
from app.modules.maintenance.models import MaintenanceOrder
from tests.integration.conftest import auth_headers

pytestmark = pytest.mark.integration

TODAY = datetime.now(UTC).date()
PAST = (TODAY - timedelta(days=10)).isoformat()
FUTURE = (TODAY + timedelta(days=10)).isoformat()

SEED = """
INSERT INTO vessels (code, name, vessel_type_id, status, deadweight_t, fuel_capacity_m3,
                     crew_capacity, build_year, home_port)
SELECT v.code, v.name, t.id, 'operating', 4000, 900, 20, 2015, 'Base Alfa (fictitious)'
FROM (VALUES ('SIM-PSV-01', 'Austral Petrel', 'PSV'), ('SIM-RSV-01', 'Coral Skua', 'RSV'))
     AS v(code, name, type)
JOIN vessel_types t ON t.code = v.type;

INSERT INTO equipment (code, vessel_id, equipment_type_id, name, manufacturer, installed_on,
                       criticality)
SELECT e.code, v.id, t.id, e.name, 'Nordvik Marine Works', '2015-01-01', 'critical'
FROM (VALUES ('SIM-PSV-01-ME1', 'SIM-PSV-01', 'MAIN_ENGINE', 'Main engine 1'),
             ('SIM-RSV-01-HY1', 'SIM-RSV-01', 'HYDRAULIC', 'Hydraulic power unit 1'))
     AS e(code, vessel, type, name)
JOIN vessels v ON v.code = e.vessel
JOIN equipment_types t ON t.code = e.type;

INSERT INTO equipment_readings (equipment_id, recorded_at, temperature_c, pressure_bar,
                                vibration_mm_s, operating_hours)
SELECT e.id, r.at::timestamptz, 80, 4, 3, r.hours
FROM (VALUES ('SIM-PSV-01-ME1', '2026-01-02T10:00Z', 1000.0),
             ('SIM-PSV-01-ME1', '2026-06-02T10:00Z', 1900.0),
             ('SIM-RSV-01-HY1', '2026-02-02T10:00Z', 500.0),
             ('SIM-RSV-01-HY1', '2026-09-02T10:00Z', 800.0)) AS r(code, at, hours)
JOIN equipment e ON e.code = r.code;

INSERT INTO maintenance_orders (code, equipment_id, maintenance_type_id, priority, status, title,
                                failure_mode, opened_at, due_date, started_at, completed_at,
                                downtime_hours, labor_cost, parts_cost)
SELECT o.code, e.id, t.id, o.priority, o.status, o.title, o.failure, o.opened::timestamptz,
       o.due::date, o.started::timestamptz, o.done::timestamptz, o.downtime, o.labor, o.parts
FROM (VALUES
  ('SIM-MO-00001', 'SIM-PSV-01-ME1', 'CORRECTIVE', 'critical', 'completed', 'Injector repair',
   'Fuel injector failure', '2026-03-01T10:00Z', '2026-03-03', '2026-03-01T11:00Z',
   '2026-03-01T21:00Z', 10.0, 950.00, 12000.00),
  ('SIM-MO-00002', 'SIM-PSV-01-ME1', 'CORRECTIVE', 'critical', 'completed', 'Bearing change',
   'Turbocharger bearing wear', '2026-04-01T10:00Z', '2026-04-03', '2026-04-01T11:00Z',
   '2026-04-02T07:00Z', 20.0, 1900.00, 30000.00),
  ('SIM-MO-00003', 'SIM-RSV-01-HY1', 'PREVENTIVE', 'medium', 'open', 'Service at 2500 h',
   NULL, '2026-11-20T08:00Z', CAST(:past AS text), NULL, NULL, NULL, 0, 0),
  ('SIM-MO-00004', 'SIM-RSV-01-HY1', 'INSPECTION', 'low', 'scheduled', 'Annual inspection',
   NULL, '2026-11-25T08:00Z', CAST(:future AS text), NULL, NULL, NULL, 0, 0)
) AS o(code, equipment, type, priority, status, title, failure, opened, due, started, done,
       downtime, labor, parts)
JOIN equipment e ON e.code = o.equipment
JOIN maintenance_types t ON t.code = o.type
"""

NEW_ORDER = {
    "equipment_code": "SIM-PSV-01-ME1",
    "maintenance_type": "CORRECTIVE",
    "priority": "high",
    "title": "Cooling water leak",
    "failure_mode": "Cooling water leak",
    "due_date": FUTURE,
}


@pytest.fixture
def orders(db: Session, demo_users) -> None:
    for statement in SEED.split(";"):
        if statement.strip():
            db.execute(text(statement), {"past": PAST, "future": FUTURE})
    db.commit()


def _codes(response) -> list[str]:
    assert response.status_code == 200, response.text
    return [item["code"] for item in response.json()["items"]]


def _create(client, role="Maintenance Analyst", **change):
    return client.post(
        "/api/v1/maintenance/orders",
        json={**NEW_ORDER, **change},
        headers=auth_headers(client, role),
    )


def test_list_newest_first_and_filters(client, orders) -> None:
    headers = auth_headers(client, "Viewer")
    url = "/api/v1/maintenance/orders"
    assert _codes(client.get(url, headers=headers)) == [
        "SIM-MO-00004",
        "SIM-MO-00003",
        "SIM-MO-00002",
        "SIM-MO-00001",
    ]
    assert _codes(client.get(url, params={"vessel_code": "SIM-RSV-01"}, headers=headers)) == [
        "SIM-MO-00004",
        "SIM-MO-00003",
    ]
    assert _codes(
        client.get(url, params={"maintenance_type": "CORRECTIVE", "sort": "code"}, headers=headers)
    ) == [
        "SIM-MO-00001",
        "SIM-MO-00002",
    ]
    assert _codes(client.get(url, params={"status": "scheduled"}, headers=headers)) == [
        "SIM-MO-00004"
    ]
    assert _codes(client.get(url, params={"overdue": True}, headers=headers)) == ["SIM-MO-00003"]
    assert _codes(
        client.get(
            url, params={"opened_from": "2026-04-01", "opened_to": "2026-11-21"}, headers=headers
        )
    ) == [
        "SIM-MO-00003",
        "SIM-MO-00002",
    ]
    assert _codes(client.get(url, params={"search": "bearing"}, headers=headers)) == [
        "SIM-MO-00002"
    ]


def test_overdue_flags_and_cost_restriction(client, orders) -> None:
    viewer = client.get(
        "/api/v1/maintenance/orders/SIM-MO-00003", headers=auth_headers(client, "Viewer")
    ).json()
    assert (viewer["overdue"], viewer["days_overdue"]) == (True, 10)
    assert (viewer["labor_cost"], viewer["parts_cost"], viewer["costs_restricted"]) == (
        None,
        None,
        True,
    )
    analyst = client.get(
        "/api/v1/maintenance/orders/SIM-MO-00001", headers=auth_headers(client, "Data Analyst")
    ).json()
    assert (analyst["labor_cost"], analyst["parts_cost"]) == ("950.00", "12000.00")
    assert (analyst["vessel_name"], analyst["equipment_criticality"]) == (
        "Austral Petrel",
        "critical",
    )


def test_maintenance_analyst_opens_an_order_with_an_application_code(client, orders, db) -> None:
    response = _create(client)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["code"].startswith("SIM-MO-A")
    assert response.headers["location"] == f"/api/v1/maintenance/orders/{body['code']}"
    assert (body["status"], body["overdue"], body["vessel_code"]) == ("open", False, "SIM-PSV-01")
    second = _create(client, title="Second leak").json()
    assert int(second["code"][-5:]) == int(body["code"][-5:]) + 1
    order = db.scalars(select(MaintenanceOrder).where(MaintenanceOrder.code == body["code"])).one()
    entry = db.scalars(
        select(AuditLog).where(
            AuditLog.action == "CREATE",
            AuditLog.entity_type == "maintenance_order",
            AuditLog.entity_id == order.id,
        )
    ).one()
    assert entry.changes["code"]["after"] == body["code"]
    assert order.created_by_user_id == entry.user_id


@pytest.mark.parametrize("role", ["Viewer", "Data Analyst", "Operations Manager"])
def test_roles_without_maintenance_write_get_403(client, orders, role) -> None:
    assert _create(client, role=role).status_code == 403
    patch = client.patch(
        "/api/v1/maintenance/orders/SIM-MO-00003",
        json={"priority": "high"},
        headers=auth_headers(client, role),
    )
    assert patch.status_code == 403


@pytest.mark.parametrize(
    ("change", "status_code", "message"),
    [
        ({"failure_mode": None}, 422, "needs a failure_mode"),
        ({"maintenance_type": "PREVENTIVE"}, 422, "Only corrective"),
        ({"equipment_code": "SIM-PSV-01-XX9"}, 404, "not found"),
        ({"due_date": "2020-01-01"}, 422, "past"),
        ({"code": "SIM-MO-99999"}, 422, None),  # the code is assigned, not chosen
    ],
)
def test_create_validation(client, orders, change, status_code, message) -> None:
    response = _create(client, **change)
    assert response.status_code == status_code, response.text
    if message:
        assert message in response.json()["detail"]


def test_workflow_start_complete_and_audit(client, orders, db) -> None:
    headers = auth_headers(client, "Maintenance Analyst")
    url = "/api/v1/maintenance/orders/SIM-MO-00003"
    started = client.patch(url, json={"status": "in_progress"}, headers=headers).json()
    assert started["status"] == "in_progress" and started["started_at"] is not None
    done = client.patch(url, json={"status": "completed", "labor_cost": "380.00"}, headers=headers)
    assert done.status_code == 200, done.text
    body = done.json()
    assert body["status"] == "completed" and body["completed_at"] is not None
    assert Decimal(body["downtime_hours"]) >= 0  # measured from start to completion
    assert (body["overdue"], body["labor_cost"]) == (False, "380.00")
    entries = db.scalars(
        select(AuditLog).where(
            AuditLog.action == "UPDATE", AuditLog.entity_type == "maintenance_order"
        )
    ).all()
    assert [entry.changes["status"] for entry in entries] == [
        {"before": "open", "after": "in_progress"},
        {"before": "in_progress", "after": "completed"},
    ]
    final = client.patch(url, json={"priority": "low"}, headers=headers)
    assert final.status_code == 422
    assert "can no longer change" in final.json()["detail"]


def test_workflow_refuses_skipping_steps(client, orders) -> None:
    response = client.patch(
        "/api/v1/maintenance/orders/SIM-MO-00004",
        json={"status": "completed"},
        headers=auth_headers(client, "Administrator"),
    )
    assert response.status_code == 422
    assert "from scheduled to completed" in response.json()["detail"]


def test_downtime_sent_when_completing_is_kept(client, orders) -> None:
    headers = auth_headers(client, "Maintenance Analyst")
    url = "/api/v1/maintenance/orders/SIM-MO-00004"
    client.patch(url, json={"status": "in_progress"}, headers=headers)
    body = client.patch(
        url, json={"status": "completed", "downtime_hours": "1.50"}, headers=headers
    ).json()
    assert body["downtime_hours"] == "1.50"


def test_update_errors(client, orders) -> None:
    headers = auth_headers(client, "Maintenance Analyst")
    assert (
        client.patch(
            "/api/v1/maintenance/orders/SIM-MO-99999", json={"priority": "low"}, headers=headers
        ).status_code
        == 404
    )
    bad = client.patch(
        "/api/v1/maintenance/orders/SIM-MO-00003", json={"failure_mode": "Leak"}, headers=headers
    )
    assert bad.status_code == 422  # a preventive order has no failure mode
    assert (
        client.patch(
            "/api/v1/maintenance/orders/SIM-MO-00003", json={"status": None}, headers=headers
        ).status_code
        == 422
    )


def test_reliability_matches_the_reference_queries(client, orders, db) -> None:
    params = {"start": "2026-01-01", "end": "2027-01-01"}
    body = client.get(
        "/api/v1/maintenance/reliability", params=params, headers=auth_headers(client, "Viewer")
    ).json()
    fleet = body["fleet"]
    assert (fleet["failures"], fleet["mtbf_h"], fleet["repairs"], fleet["mttr_h"]) == (
        2,
        "600.0",
        2,
        "15.0",
    )
    rows = {row["equipment_code"]: row for row in body["equipment"]}
    assert body["equipment"][0]["equipment_code"] == "SIM-PSV-01-ME1"  # most failures first
    assert (rows["SIM-PSV-01-ME1"]["failures"], rows["SIM-PSV-01-ME1"]["mtbf_h"]) == (2, "450.0")
    assert (rows["SIM-RSV-01-HY1"]["failures"], rows["SIM-RSV-01-HY1"]["mtbf_h"]) == (0, None)
    period = {
        "period_start": TODAY.replace(year=2026, month=1, day=1),
        "period_end": TODAY.replace(year=2027, month=1, day=1),
        "vessel_code": None,
    }
    per_item = run_kpi_rows(db, "reliability_by_equipment", **period)
    fleet_sql = run_kpi(db, "mtbf", **period)
    assert sum(row["run_hours"] for row in per_item) == fleet_sql["run_hours"]
    assert sum(row["failures"] for row in per_item) == fleet_sql["failures"]


def test_csv_export_hides_costs_without_costs_read(client, orders, db) -> None:
    response = client.get(
        "/api/v1/maintenance/orders/export.csv",
        params={"maintenance_type": "CORRECTIVE"},
        headers=auth_headers(client, "Data Analyst"),
    )
    assert response.status_code == 200
    rows = list(csv.DictReader(io.StringIO(response.text)))
    assert sorted(row["code"] for row in rows) == ["SIM-MO-00001", "SIM-MO-00002"]
    assert {row["labor_cost"] for row in rows} == {"950.00", "1900.00"}
    entry = db.scalars(select(AuditLog).where(AuditLog.action == "EXPORT")).one()
    assert (entry.entity_type, entry.changes["rows"]) == ("maintenance_order", 2)
    assert (
        client.get(
            "/api/v1/maintenance/orders/export.csv", headers=auth_headers(client, "Viewer")
        ).status_code
        == 403
    )


def test_maintenance_works_with_the_api_database_role(client, orders, db) -> None:
    headers = auth_headers(client, "Maintenance Analyst")
    db.execute(text("SET LOCAL ROLE ooad_api"))  # includes nextval() on the code sequence
    created = _create(client)
    assert created.status_code == 201, created.text
    code = created.json()["code"]
    url = f"/api/v1/maintenance/orders/{code}"
    assert client.patch(url, json={"status": "in_progress"}, headers=headers).status_code == 200
    assert client.get("/api/v1/maintenance/orders", headers=headers).status_code == 200
    assert client.get("/api/v1/maintenance/reliability", headers=headers).status_code == 200
