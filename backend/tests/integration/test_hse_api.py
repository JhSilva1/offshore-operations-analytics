"""HSE endpoints against the real schema: rates against the reference queries, days since the
last lost-time injury, the event list and its filters, CSV export, permissions."""

import csv
import io
from datetime import UTC, datetime

import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.db.reference_queries import run_kpi, run_kpi_rows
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

INSERT INTO hse_worked_hours (vessel_id, month, person_days, worked_hours)
SELECT v.id, h.month::date, h.days, h.days * 12
FROM (VALUES ('SIM-PSV-01', '2026-03-01', 500), ('SIM-PSV-01', '2026-04-01', 500),
             ('SIM-RSV-01', '2026-03-01', 1500), ('SIM-RSV-01', '2026-04-01', 1500))
     AS h(vessel, month, days)
JOIN vessels v ON v.code = h.vessel;

INSERT INTO hse_events (code, vessel_id, occurred_at, event_type, severity, title, lost_days,
                        status, closed_at)
SELECT e.code, v.id, e.at::timestamptz, e.type, e.severity, e.title, e.lost_days, e.status,
       e.closed::timestamptz
FROM (VALUES
  ('SIM-HSE-00001', 'SIM-PSV-01', '2026-03-03T10:00Z', 'observation', 'low',
   'Loose grating near the engine room entrance', NULL, 'closed', '2026-03-05T10:00Z'),
  ('SIM-HSE-00002', 'SIM-PSV-01', '2026-03-10T14:00Z', 'near_miss', 'high',
   'Dropped shackle landed near the work area', NULL, 'closed', '2026-03-20T10:00Z'),
  ('SIM-HSE-00003', 'SIM-RSV-01', '2026-03-15T08:00Z', 'lost_time_injury', 'high',
   'Back injury while handling a heavy load', 6, 'closed', '2026-04-20T10:00Z'),
  ('SIM-HSE-00004', 'SIM-RSV-01', '2026-04-02T09:00Z', 'medical_treatment', 'medium',
   'Wrist sprain after a fall on the stairs, treated ashore', NULL, 'closed',
   '2026-04-12T09:00Z'),
  ('SIM-HSE-00005', 'SIM-RSV-01', '2026-04-20T09:00Z', 'first_aid', 'low',
   'Small cut on the hand while opening a crate', NULL, 'open', NULL)
) AS e(code, vessel, at, type, severity, title, lost_days, status, closed)
JOIN vessels v ON v.code = e.vessel
"""

PERIOD = {"start": "2026-03-01", "end": "2026-05-01"}


@pytest.fixture
def hse(db: Session, demo_users) -> None:
    for statement in SEED.split(";\n\n"):
        db.execute(text(statement))
    db.commit()


def test_summary_matches_the_reference_queries(client, hse, db) -> None:
    response = client.get(
        "/api/v1/hse/summary", params=PERIOD, headers=auth_headers(client, "Viewer")
    )
    assert response.status_code == 200, response.text
    body = response.json()
    rates = body["rates"]
    assert rates["worked_hours"] == "48000.0"  # 4,000 person-days x 12 h
    assert (rates["events"], rates["recordable_injuries"], rates["lost_time_injuries"]) == (5, 2, 1)
    assert rates["trir"] == "8.33"  # 2 x 200,000 / 48,000
    assert rates["ltir"] == "4.17"
    assert rates["near_miss_rate"] == "4.17"
    assert rates["lost_days"] == 6
    params = {"period_start": "2026-03-01", "period_end": "2026-05-01", "vessel_code": None}
    assert str(run_kpi(db, "hse_rates", **params)["trir"]) == rates["trir"]
    months = body["months"]
    assert [m["month"] for m in months] == ["2026-03-01", "2026-04-01"]
    assert sum(m["events"] for m in months) == rates["events"]
    vessels = {v["vessel_code"]: v for v in body["vessels"]}
    assert vessels["SIM-RSV-01"]["trir"] == "11.11"  # 2 x 200,000 / 36,000
    assert vessels["SIM-PSV-01"]["trir"] == "0.00"
    reference = run_kpi_rows(
        db, "hse_by_vessel", period_start="2026-03-01", period_end="2026-05-01"
    )
    assert [r["vessel_code"] for r in reference] == [v["vessel_code"] for v in body["vessels"]]
    assert body["open_investigations"] == 1
    last = datetime.fromisoformat(body["last_lost_time_injury_at"])
    expected = (datetime.now(UTC).date() - last.date()).days
    assert body["days_since_lost_time_injury"] == expected


def test_summary_for_one_vessel_and_bad_input(client, hse) -> None:
    headers = auth_headers(client, "Viewer")
    one = client.get(
        "/api/v1/hse/summary", params={**PERIOD, "vessel_code": "SIM-PSV-01"}, headers=headers
    ).json()
    assert (one["rates"]["events"], one["rates"]["recordable_injuries"]) == (2, 0)
    assert one["vessels"] == [] and one["days_since_lost_time_injury"] is None
    assert one["open_investigations"] == 0
    unknown = {**PERIOD, "vessel_code": "SIM-XXX-99"}
    assert client.get("/api/v1/hse/summary", params=unknown, headers=headers).status_code == 404
    backwards = {"start": "2026-05-01", "end": "2026-03-01"}
    assert client.get("/api/v1/hse/summary", params=backwards, headers=headers).status_code == 422


def test_event_list_and_filters(client, hse) -> None:
    headers = auth_headers(client, "Viewer")

    def codes(**params) -> list[str]:
        response = client.get("/api/v1/hse/events", params=params, headers=headers)
        assert response.status_code == 200, response.text
        return [item["code"] for item in response.json()["items"]]

    assert codes() == [f"SIM-HSE-0000{n}" for n in (5, 4, 3, 2, 1)]
    assert codes(event_type="lost_time_injury") == ["SIM-HSE-00003"]
    assert codes(status="open") == ["SIM-HSE-00005"]
    assert codes(severity="high", vessel_code="SIM-PSV-01") == ["SIM-HSE-00002"]
    assert codes(start="2026-04-02", end="2026-04-02") == ["SIM-HSE-00004"]  # end day included
    assert codes(search="shackle") == ["SIM-HSE-00002"]
    assert (
        client.get("/api/v1/hse/events", params={"sort": "x"}, headers=headers).status_code == 422
    )


def test_csv_export_is_audited_and_needs_reports_export(client, hse, db) -> None:
    response = client.get(
        "/api/v1/hse/events/export.csv",
        params={"vessel_code": "SIM-RSV-01"},
        headers=auth_headers(client, "Data Analyst"),
    )
    assert response.status_code == 200
    rows = list(csv.DictReader(io.StringIO(response.text)))
    assert [row["code"] for row in rows] == ["SIM-HSE-00005", "SIM-HSE-00004", "SIM-HSE-00003"]
    entry = db.scalars(select(AuditLog).where(AuditLog.entity_type == "hse_event")).one()
    assert entry.changes["rows"] == 3
    viewer = client.get("/api/v1/hse/events/export.csv", headers=auth_headers(client, "Viewer"))
    assert viewer.status_code == 403


def test_every_role_reads_hse_and_nobody_writes(client, hse) -> None:
    for role in ("Administrator", "Operations Manager", "Maintenance Analyst", "Data Analyst"):
        response = client.get("/api/v1/hse/events", headers=auth_headers(client, role))
        assert response.status_code == 200, role
    admin = auth_headers(client, "Administrator")
    assert client.post("/api/v1/hse/events", json={}, headers=admin).status_code == 405
    assert client.get("/api/v1/hse/events").status_code == 401


def test_hse_works_with_the_api_database_role(client, hse, db) -> None:
    headers = auth_headers(client, "Viewer")
    db.execute(text("SET LOCAL ROLE ooad_api"))
    assert client.get("/api/v1/hse/summary", params=PERIOD, headers=headers).status_code == 200
    assert client.get("/api/v1/hse/events", headers=headers).status_code == 200
