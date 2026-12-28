"""Alert endpoints against the real schema: list and filters, summary, budget figures hidden
without costs:read, acknowledge and resolve (audited, 409 when repeated), permissions."""

import csv
import io

import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.modules.audit.models import AuditLog
from tests.integration.conftest import auth_headers

pytestmark = pytest.mark.integration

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
FROM (VALUES ('SIM-PSV-01-ME1', 'SIM-PSV-01', 'MAIN_ENGINE', 'Main engine 1'))
     AS e(code, vessel, type, name)
JOIN vessels v ON v.code = e.vessel
JOIN equipment_types t ON t.code = e.type;

INSERT INTO alerts (rule_code, dedup_key, severity, vessel_id, equipment_id, title, message,
                    triggered_at, resolved_at, context)
SELECT a.rule, a.key, a.severity, v.id, e.id, a.title, a.message, a.at::timestamptz,
       a.resolved::timestamptz, a.context::jsonb
FROM (VALUES
  ('EQUIPMENT_ANOMALY', 'SIM-PSV-01-ME1@2026-11-20T04:00Z', 'critical', 'SIM-PSV-01',
   'SIM-PSV-01-ME1', 'Sensor anomaly on SIM-PSV-01-ME1: slow drift in temperature_c',
   '12 readings flagged.', '2026-11-20T04:00Z', NULL, '{"flags": 12}'),
  ('MAINTENANCE_OVERDUE', 'MO-2026-0042', 'warning', 'SIM-PSV-01', 'SIM-PSV-01-ME1',
   'Maintenance order MO-2026-0042 is overdue', 'Oil change was due on 2026-11-10.',
   '2026-11-11T00:00Z', NULL, '{"order_code": "MO-2026-0042"}'),
  ('BUDGET_OVERRUN', 'SIM-RSV-01@2026-10', 'warning', 'SIM-RSV-01', NULL,
   'SIM-RSV-01 over budget in October 2026: +14.20%',
   'Operating cost of SIM-RSV-01 in October 2026 was 571,000.00 USD against 500,000.00 USD.',
   '2026-11-01T00:00Z', NULL,
   '{"vessel_code": "SIM-RSV-01", "month": "2026-10", "actual_usd": "571000.00",
     "budget_usd": "500000.00", "variance_pct": "14.20"}'),
  ('EQUIPMENT_ANOMALY', 'SIM-PSV-01-ME1@2026-09-02T10:00Z', 'info', 'SIM-PSV-01',
   'SIM-PSV-01-ME1', 'Sensor anomaly on SIM-PSV-01-ME1: spikes in vibration_mm_s',
   '2 readings flagged.', '2026-09-02T10:00Z', '2026-09-04T12:00Z',
   '{"flags": 2, "resolved_by_rule": true}')
) AS a(rule, key, severity, vessel, equipment, title, message, at, resolved, context)
JOIN vessels v ON v.code = a.vessel
LEFT JOIN equipment e ON e.code = a.equipment
"""


@pytest.fixture
def alerts(db: Session, demo_users) -> dict[str, int]:
    for statement in SEED.split(";\n\n"):
        db.execute(text(statement))
    db.commit()
    return dict(db.execute(text("SELECT dedup_key, id FROM alerts")).all())


def _titles(response) -> list[str]:
    assert response.status_code == 200, response.text
    return [item["title"] for item in response.json()["items"]]


def test_unresolved_first_most_severe_first(client, alerts) -> None:
    headers = auth_headers(client, "Operations Manager")
    assert _titles(client.get("/api/v1/alerts", headers=headers)) == [
        "Sensor anomaly on SIM-PSV-01-ME1: slow drift in temperature_c",
        "Maintenance order MO-2026-0042 is overdue",  # warning, raised after the budget one
        "SIM-RSV-01 over budget in October 2026: +14.20%",
    ]
    every = client.get("/api/v1/alerts", params={"state": "all"}, headers=headers).json()
    assert every["total"] == 4
    resolved = [i for i in every["items"] if i["state"] == "resolved"]
    assert resolved[0]["resolved_by"] == "rule"
    filtered = client.get(
        "/api/v1/alerts",
        params={"rule_code": "MAINTENANCE_OVERDUE", "vessel_code": "SIM-PSV-01"},
        headers=headers,
    ).json()["items"]
    assert [(i["order_code"], i["equipment_code"]) for i in filtered] == [
        ("MO-2026-0042", "SIM-PSV-01-ME1")
    ]
    assert _titles(client.get("/api/v1/alerts", params={"search": "budget"}, headers=headers)) == [
        "SIM-RSV-01 over budget in October 2026: +14.20%"
    ]
    assert client.get("/api/v1/alerts", params={"state": "x"}, headers=headers).status_code == 422


def test_summary_counts_what_waits(client, alerts) -> None:
    body = client.get("/api/v1/alerts/summary", headers=auth_headers(client, "Viewer")).json()
    assert body == {
        "open": 3,
        "acknowledged": 0,
        "by_severity": {"critical": 1, "warning": 2, "info": 0},
    }


def test_budget_figures_hidden_without_costs_read(client, alerts) -> None:
    alert_id = alerts["SIM-RSV-01@2026-10"]
    viewer = client.get(f"/api/v1/alerts/{alert_id}", headers=auth_headers(client, "Viewer"))
    body = viewer.json()
    assert body["title"] == "SIM-RSV-01 over budget in October 2026"
    assert "USD" not in body["message"] and body["costs_restricted"] is True
    assert body["context"] == {"vessel_code": "SIM-RSV-01", "month": "2026-10"}
    analyst = client.get(f"/api/v1/alerts/{alert_id}", headers=auth_headers(client, "Data Analyst"))
    assert analyst.json()["context"]["variance_pct"] == "14.20"
    assert (
        client.get("/api/v1/alerts/999999", headers=auth_headers(client, "Viewer")).status_code
        == 404
    )


def test_acknowledge_then_resolve_is_audited(client, alerts, db) -> None:
    alert_id = alerts["MO-2026-0042"]
    headers = auth_headers(client, "Maintenance Analyst")
    acked = client.post(f"/api/v1/alerts/{alert_id}/acknowledge", headers=headers)
    assert acked.status_code == 200, acked.text
    assert acked.json()["state"] == "acknowledged"
    assert acked.json()["acknowledged_by"]
    again = client.post(f"/api/v1/alerts/{alert_id}/acknowledge", headers=headers)
    assert again.status_code == 409

    done = client.post(
        f"/api/v1/alerts/{alert_id}/resolve",
        json={"note": "  Order rescheduled.  "},
        headers=headers,
    )
    assert done.status_code == 200, done.text
    body = done.json()
    assert (body["state"], body["resolution_note"]) == ("resolved", "Order rescheduled.")
    assert body["resolved_by"] == body["acknowledged_by"]
    assert client.post(f"/api/v1/alerts/{alert_id}/resolve", headers=headers).status_code == 409

    entries = db.scalars(
        select(AuditLog).where(AuditLog.entity_type == "alert").order_by(AuditLog.id)
    ).all()
    assert [e.changes["state"]["after"] for e in entries] == ["acknowledged", "resolved"]
    assert entries[1].changes["note"] == "Order rescheduled."
    assert {e.entity_id for e in entries} == {alert_id}


def test_resolve_without_acknowledging_first(client, alerts) -> None:
    alert_id = alerts["SIM-PSV-01-ME1@2026-11-20T04:00Z"]
    response = client.post(
        f"/api/v1/alerts/{alert_id}/resolve", headers=auth_headers(client, "Operations Manager")
    )
    assert response.status_code == 200, response.text
    assert response.json()["acknowledged_at"] is not None
    assert response.json()["resolution_note"] is None


def test_writes_need_alerts_write_and_no_create_or_delete(client, alerts) -> None:
    alert_id = alerts["MO-2026-0042"]
    for role in ("Viewer", "Data Analyst"):
        headers = auth_headers(client, role)
        assert (
            client.post(f"/api/v1/alerts/{alert_id}/acknowledge", headers=headers).status_code
            == 403
        )
    admin = auth_headers(client, "Administrator")
    assert client.post("/api/v1/alerts", json={}, headers=admin).status_code == 405
    assert client.delete(f"/api/v1/alerts/{alert_id}", headers=admin).status_code == 405
    bad = client.post(f"/api/v1/alerts/{alert_id}/resolve", json={"note": "x" * 501}, headers=admin)
    assert bad.status_code == 422


def test_alerts_work_with_the_api_database_role(client, alerts, db) -> None:
    headers = auth_headers(client, "Operations Manager")
    db.execute(text("SET LOCAL ROLE ooad_api"))
    assert client.get("/api/v1/alerts", headers=headers).status_code == 200
    assert client.get("/api/v1/alerts/summary", headers=headers).status_code == 200
    alert_id = alerts["MO-2026-0042"]
    assert client.post(f"/api/v1/alerts/{alert_id}/acknowledge", headers=headers).status_code == 200


def test_csv_export_is_audited_and_hides_budget_figures(client, alerts, db) -> None:
    response = client.get(
        "/api/v1/alerts/export.csv",
        params={"state": "all"},
        headers=auth_headers(client, "Data Analyst"),
    )
    assert response.status_code == 200
    rows = list(csv.DictReader(io.StringIO(response.text)))
    assert len(rows) == 4
    assert "SIM-RSV-01 over budget in October 2026: +14.20%" in {r["title"] for r in rows}
    entry = db.scalars(
        select(AuditLog).where(AuditLog.entity_type == "alert", AuditLog.action == "EXPORT")
    ).one()
    assert entry.changes["rows"] == 4
    viewer = client.get("/api/v1/alerts/export.csv", headers=auth_headers(client, "Viewer"))
    assert viewer.status_code == 403  # no reports:export
