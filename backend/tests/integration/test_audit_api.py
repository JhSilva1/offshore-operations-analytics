"""Audit trail endpoints: only audit:read sees them, filters, labels for known entities, CSV
export that is itself audited, and the trail stays append-only."""

import csv
import io

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.modules.audit.models import AuditLog
from tests.integration.conftest import auth_headers

pytestmark = pytest.mark.integration

SEED = """
INSERT INTO vessels (code, name, vessel_type_id, status, deadweight_t, fuel_capacity_m3,
                     crew_capacity, build_year, home_port)
SELECT 'SIM-PSV-01', 'Austral Petrel', t.id, 'operating', 4000, 900, 20, 2015,
       'Base Alfa (fictitious)'
FROM vessel_types t WHERE t.code = 'PSV';

INSERT INTO audit_logs (occurred_at, user_id, action, entity_type, entity_id, ip_address,
                        changes)
SELECT a.at::timestamptz, u.id, a.action, a.entity,
       COALESCE(a.entity_id, (SELECT id FROM vessels WHERE a.entity = 'vessel')),
       a.ip::inet, a.changes::jsonb
FROM (VALUES
  ('2026-11-02T10:00Z', 'Operations Manager', 'UPDATE', 'vessel', NULL, '10.0.0.5',
   '{"status": {"before": "operating", "after": "maintenance"}}'),
  ('2026-11-03T09:00Z', 'Maintenance Analyst', 'UPDATE', 'alert', 42, NULL,
   '{"state": {"before": "open", "after": "acknowledged"}}'),
  ('2026-11-05T18:30Z', NULL, 'LOGIN_FAILED', 'user', NULL, '10.0.0.9',
   '{"email": "someone@example.com"}')
) AS a(at, role, action, entity, entity_id, ip, changes)
LEFT JOIN roles r ON r.name = a.role
LEFT JOIN users u ON u.role_id = r.id
"""


@pytest.fixture
def trail(db: Session, demo_users) -> None:
    for statement in SEED.split(";\n\n"):
        db.execute(text(statement))
    db.commit()


def _actions(response) -> list[str]:
    assert response.status_code == 200, response.text
    return [(item["action"], item["entity_type"]) for item in response.json()["items"]]


def test_only_audit_read_sees_the_trail(client, trail) -> None:
    for role in ("Operations Manager", "Data Analyst", "Viewer", "Maintenance Analyst"):
        response = client.get("/api/v1/audit", headers=auth_headers(client, role))
        assert response.status_code == 403, role
    assert client.get("/api/v1/audit").status_code == 401


def test_filters_and_labels(client, trail) -> None:
    headers = auth_headers(client, "Administrator")
    params = {"start": "2026-11-01", "end": "2026-11-30"}
    assert _actions(client.get("/api/v1/audit", params=params, headers=headers)) == [
        ("LOGIN_FAILED", "user"),
        ("UPDATE", "alert"),
        ("UPDATE", "vessel"),
    ]
    items = client.get("/api/v1/audit", params=params, headers=headers).json()["items"]
    vessel = items[2]
    assert (vessel["entity_label"], vessel["ip_address"]) == ("SIM-PSV-01", "10.0.0.5")
    assert vessel["user_email"] and vessel["changes"]["status"]["after"] == "maintenance"
    assert items[1]["entity_label"] == "Alert #42"
    assert items[0]["user_email"] is None

    only = {**params, "action": "UPDATE", "entity_type": "alert"}
    assert _actions(client.get("/api/v1/audit", params=only, headers=headers)) == [
        ("UPDATE", "alert")
    ]
    by_user = {**params, "user": "maintenance"}
    assert _actions(client.get("/api/v1/audit", params=by_user, headers=headers)) == [
        ("UPDATE", "alert")
    ]
    one_day = {"start": "2026-11-03", "end": "2026-11-03"}  # end is included
    assert _actions(client.get("/api/v1/audit", params=one_day, headers=headers)) == [
        ("UPDATE", "alert")
    ]
    backwards = {"start": "2026-11-05", "end": "2026-11-01"}
    assert client.get("/api/v1/audit", params=backwards, headers=headers).status_code == 422


def test_facets(client, trail) -> None:
    body = client.get("/api/v1/audit/facets", headers=auth_headers(client, "Administrator")).json()
    assert "AI_QUERY" in body["actions"]
    assert {"alert", "user", "vessel"} <= set(body["entity_types"])


def test_csv_export_is_audited(client, trail, db) -> None:
    headers = auth_headers(client, "Administrator")
    response = client.get(
        "/api/v1/audit/export.csv",
        params={"start": "2026-11-01", "end": "2026-11-30"},
        headers=headers,
    )
    assert response.status_code == 200
    rows = list(csv.DictReader(io.StringIO(response.text)))
    assert [row["action"] for row in rows] == ["LOGIN_FAILED", "UPDATE", "UPDATE"]
    entry = db.scalars(select(AuditLog).where(AuditLog.entity_type == "audit_log")).one()
    assert (entry.action, entry.changes["rows"]) == ("EXPORT", 3)


def test_the_trail_stays_append_only(client, trail, db) -> None:
    headers = auth_headers(client, "Administrator")
    before = db.scalar(select(func.count()).select_from(AuditLog))
    assert client.delete("/api/v1/audit", headers=headers).status_code == 405
    assert client.post("/api/v1/audit", json={}, headers=headers).status_code == 405
    assert db.scalar(select(func.count()).select_from(AuditLog)) == before


def test_audit_works_with_the_api_database_role(client, trail, db) -> None:
    headers = auth_headers(client, "Administrator")
    db.execute(text("SET LOCAL ROLE ooad_api"))
    for url in ("", "/facets"):
        assert client.get(f"/api/v1/audit{url}", headers=headers).status_code == 200, url
