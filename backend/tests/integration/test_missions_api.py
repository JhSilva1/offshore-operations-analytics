"""Mission endpoints against the real schema: list and filters, detail with fuel, the
performance KPIs against the reference queries, the timeline, CSV export, permissions."""

import csv
import io
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.db.reference_queries import run_kpi, run_kpi_rows
from app.modules.audit.models import AuditLog
from tests.integration.conftest import auth_headers

pytestmark = pytest.mark.integration

NOW = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)


def _at(days: float) -> str:
    return (NOW + timedelta(days=days)).isoformat()


SEED = """
INSERT INTO vessels (code, name, vessel_type_id, status, deadweight_t, fuel_capacity_m3,
                     crew_capacity, build_year, home_port)
SELECT v.code, v.name, t.id, 'operating', 4000, 900, 20, 2015, 'Base Alfa (fictitious)'
FROM (VALUES ('SIM-PSV-01', 'Austral Petrel', 'PSV'), ('SIM-AHTS-01', 'Golden Heron', 'AHTS'),
             ('SIM-RSV-01', 'Coral Skua', 'RSV'))
     AS v(code, name, type)
JOIN vessel_types t ON t.code = v.type;

INSERT INTO missions (code, vessel_id, mission_type_id, status, planned_start, planned_end,
                      actual_start, actual_end, estimated_cost_usd, actual_cost_usd, origin,
                      destination)
SELECT m.code, v.id, t.id, m.status, m.ps::timestamptz, m.pe::timestamptz, m.as_::timestamptz,
       m.ae::timestamptz, m.est, m.act, 'Base Alfa (fictitious)', m.dest
FROM (VALUES
  ('SIM-MS-0001', 'SIM-PSV-01', 'SUPPLY', 'completed', '2026-03-01T06:00Z', '2026-03-05T06:00Z',
   '2026-03-01T06:00Z', '2026-03-05T04:00Z', 100000.00, 98000.00, 'Unit FPSO-01 (fictitious)'),
  ('SIM-MS-0002', 'SIM-PSV-01', 'SUPPLY', 'completed', '2026-04-01T06:00Z', '2026-04-03T06:00Z',
   '2026-04-01T08:00Z', '2026-04-03T16:00Z', 50000.00, 56000.00, 'Unit SS-02 (fictitious)'),
  ('SIM-MS-0003', 'SIM-AHTS-01', 'ANCHOR_HANDLING', 'completed', '2026-05-10T06:00Z',
   '2026-05-14T06:00Z', '2026-05-10T06:00Z', '2026-05-15T06:00Z', 200000.00, 230000.00,
   'Unit SS-02 (fictitious)'),
  ('SIM-MS-0004', 'SIM-AHTS-01', 'TOWING', 'cancelled', '2026-06-10T06:00Z',
   '2026-06-12T06:00Z', NULL, NULL, 80000.00, 4000.00, 'Unit SS-03 (fictitious)'),
  ('SIM-MS-0005', 'SIM-RSV-01', 'ROV_SUPPORT', 'in_progress', CAST(:running_start AS text),
   CAST(:running_end AS text), CAST(:running_start AS text), NULL, 300000.00, NULL,
   'Unit FPSO-02 (fictitious)'),
  ('SIM-MS-0006', 'SIM-PSV-01', 'SUPPLY', 'planned', CAST(:next_start AS text),
   CAST(:next_end AS text), NULL, NULL, 60000.00, NULL, 'Unit FPSO-01 (fictitious)')
) AS m(code, vessel, type, status, ps, pe, as_, ae, est, act, dest)
JOIN vessels v ON v.code = m.vessel
JOIN mission_types t ON t.code = m.type;

INSERT INTO fuel_records (vessel_id, mission_id, record_date, operating_mode, operating_hours,
                          fuel_consumed_m3, fuel_price_usd_per_m3)
SELECT m.vessel_id, m.id, f.day::date, 'transit', 24, f.fuel, 700
FROM (VALUES ('2026-03-01', 12.500), ('2026-03-02', 10.250)) AS f(day, fuel)
CROSS JOIN missions m WHERE m.code = 'SIM-MS-0001'
"""

PERIOD = {"start": "2026-01-01", "end": "2027-01-01"}


@pytest.fixture
def missions(db: Session, demo_users) -> None:
    params = {
        "running_start": _at(-5),
        "running_end": _at(-1),  # running one day past its plan
        "next_start": _at(3),
        "next_end": _at(6),
    }
    for statement in SEED.split(";"):
        if statement.strip():
            db.execute(text(statement), params)
    db.commit()


def _codes(response) -> list[str]:
    assert response.status_code == 200, response.text
    return [item["code"] for item in response.json()["items"]]


def test_list_latest_first_and_filters(client, missions) -> None:
    headers = auth_headers(client, "Viewer")
    url = "/api/v1/missions"
    assert _codes(client.get(url, headers=headers)) == [
        "SIM-MS-0006",
        "SIM-MS-0005",
        "SIM-MS-0004",
        "SIM-MS-0003",
        "SIM-MS-0002",
        "SIM-MS-0001",
    ]
    assert _codes(client.get(url, params={"vessel_code": "SIM-AHTS-01"}, headers=headers)) == [
        "SIM-MS-0004",
        "SIM-MS-0003",
    ]
    assert _codes(
        client.get(url, params={"mission_type": "SUPPLY", "sort": "code"}, headers=headers)
    ) == ["SIM-MS-0001", "SIM-MS-0002", "SIM-MS-0006"]
    assert _codes(client.get(url, params={"status": "in_progress"}, headers=headers)) == [
        "SIM-MS-0005"
    ]
    assert _codes(
        client.get(
            url, params={"start_from": "2026-04-01", "start_to": "2026-06-01"}, headers=headers
        )
    ) == ["SIM-MS-0003", "SIM-MS-0002"]
    assert _codes(client.get(url, params={"search": "ss-03"}, headers=headers)) == ["SIM-MS-0004"]
    bad = client.get(url, params={"sort": "origin"}, headers=headers)
    assert bad.status_code == 422


def test_lateness_and_cost_restriction(client, missions) -> None:
    viewer = client.get(
        "/api/v1/missions", params={"sort": "code"}, headers=auth_headers(client, "Viewer")
    )
    items = {item["code"]: item for item in viewer.json()["items"]}
    assert (items["SIM-MS-0001"]["late"], items["SIM-MS-0001"]["delay_hours"]) == (False, "0.0")
    assert (items["SIM-MS-0002"]["late"], items["SIM-MS-0002"]["delay_hours"]) == (True, "10.0")
    assert items["SIM-MS-0005"]["late"] is True  # in progress, past its planned end
    assert items["SIM-MS-0006"]["late"] is False
    assert {item["estimated_cost_usd"] for item in items.values()} == {None}
    analyst = client.get(
        "/api/v1/missions", params={"sort": "code"}, headers=auth_headers(client, "Data Analyst")
    )
    costs = {i["code"]: i["cost_variance_pct"] for i in analyst.json()["items"]}
    assert costs == {
        "SIM-MS-0001": "-2.00",
        "SIM-MS-0002": "12.00",
        "SIM-MS-0003": "15.00",
        "SIM-MS-0004": None,  # cancelled
        "SIM-MS-0005": None,
        "SIM-MS-0006": None,
    }


def test_detail_with_fuel_and_not_found(client, missions) -> None:
    headers = auth_headers(client, "Operations Manager")
    detail = client.get("/api/v1/missions/SIM-MS-0001", headers=headers)
    assert detail.status_code == 200, detail.text
    body = detail.json()
    assert (body["vessel_name"], body["mission_type_name"]) == ("Austral Petrel", "Supply run")
    assert (body["fuel_consumed_m3"], body["fuel_records"]) == ("22.750", 2)
    assert body["costs_restricted"] is False
    viewer = client.get("/api/v1/missions/SIM-MS-0001", headers=auth_headers(client, "Viewer"))
    assert viewer.json()["costs_restricted"] is True
    assert client.get("/api/v1/missions/SIM-MS-9999", headers=headers).status_code == 404


def test_performance_matches_the_reference_queries(client, missions, db) -> None:
    response = client.get(
        "/api/v1/missions/performance", params=PERIOD, headers=auth_headers(client, "Data Analyst")
    )
    assert response.status_code == 200, response.text
    body = response.json()
    params = {"period_start": "2026-01-01", "period_end": "2027-01-01", "vessel_code": None}
    fleet = run_kpi(db, "mission_performance", **params)
    assert body["fleet"]["missions_completed"] == fleet["missions_completed"] == 3
    assert body["fleet"]["completed_on_time"] == 1
    assert body["fleet"]["on_time_pct"] == "33.3"
    assert body["fleet"]["avg_delay_hours"] == "11.3"  # (0 + 10 + 24) / 3
    assert body["fleet"]["cost_variance_pct"] == "9.71"  # (384000 - 350000) / 350000
    rows = {row["mission_type"]: row for row in body["by_type"]}
    assert len(rows) == 6  # every type, also those without completed missions
    assert rows["SUPPLY"]["missions_completed"] == 2
    assert rows["TOWING"]["missions_completed"] == 0
    reference = run_kpi_rows(db, "missions_by_type", **params)
    assert sum(r["missions_completed"] for r in reference) == fleet["missions_completed"]
    assert body["status_counts"] == {
        "planned": 1,
        "in_progress": 1,
        "completed": 3,
        "cancelled": 1,
    }


def test_performance_hides_costs_and_checks_input(client, missions) -> None:
    viewer = auth_headers(client, "Viewer")
    url = "/api/v1/missions/performance"
    body = client.get(url, params=PERIOD, headers=viewer).json()
    assert body["fleet"]["on_time_pct"] == "33.3"
    assert body["fleet"]["cost_variance_pct"] is None
    assert body["costs_restricted"] is True
    one = client.get(url, params={**PERIOD, "vessel_code": "SIM-AHTS-01"}, headers=viewer)
    assert one.json()["fleet"]["missions_completed"] == 1
    assert client.get(url, params={"vessel_code": "SIM-XXX-99"}, headers=viewer).status_code == 404
    bad = client.get(url, params={"start": "2026-06-01", "end": "2026-05-01"}, headers=viewer)
    assert bad.status_code == 422


def test_timeline_lanes_and_window(client, missions) -> None:
    headers = auth_headers(client, "Viewer")
    response = client.get("/api/v1/missions/timeline", headers=headers)
    assert response.status_code == 200, response.text
    lanes = {lane["vessel_code"]: lane["missions"] for lane in response.json()["lanes"]}
    assert set(lanes) == {"SIM-AHTS-01", "SIM-PSV-01", "SIM-RSV-01"}  # empty lanes too
    assert lanes["SIM-AHTS-01"] == []
    assert [bar["code"] for bar in lanes["SIM-PSV-01"]] == ["SIM-MS-0006"]
    running = lanes["SIM-RSV-01"][0]
    assert (running["code"], running["late"]) == ("SIM-MS-0005", True)
    assert running["end"] == running["planned_end"]  # flagged late, not stretched to today
    past = client.get(
        "/api/v1/missions/timeline",
        params={"start": "2026-06-01", "end": "2026-07-01"},
        headers=headers,
    )
    assert all(lane["missions"] == [] for lane in past.json()["lanes"])  # cancelled left out
    too_long = client.get(
        "/api/v1/missions/timeline",
        params={"start": "2026-01-01", "end": "2026-06-01"},
        headers=headers,
    )
    assert too_long.status_code == 422
    unknown = client.get(
        "/api/v1/missions/timeline", params={"vessel_code": "SIM-XXX-99"}, headers=headers
    )
    assert unknown.status_code == 404


def test_csv_export_is_audited_and_needs_reports_export(client, missions, db) -> None:
    response = client.get(
        "/api/v1/missions/export.csv",
        params={"mission_type": "SUPPLY"},
        headers=auth_headers(client, "Data Analyst"),
    )
    assert response.status_code == 200
    rows = list(csv.DictReader(io.StringIO(response.text)))
    assert sorted(row["code"] for row in rows) == ["SIM-MS-0001", "SIM-MS-0002", "SIM-MS-0006"]
    assert {row["estimated_cost_usd"] for row in rows} == {"100000.00", "50000.00", "60000.00"}
    entry = db.scalars(select(AuditLog).where(AuditLog.action == "EXPORT")).one()
    assert (entry.entity_type, entry.changes["rows"]) == ("mission", 3)
    viewer = client.get("/api/v1/missions/export.csv", headers=auth_headers(client, "Viewer"))
    assert viewer.status_code == 403


def test_no_write_endpoints(client, missions) -> None:
    headers = auth_headers(client, "Administrator")
    assert client.post("/api/v1/missions", json={}, headers=headers).status_code == 405
    assert client.patch("/api/v1/missions/SIM-MS-0001", json={}, headers=headers).status_code == 405


def test_missions_work_with_the_api_database_role(client, missions, db) -> None:
    headers = auth_headers(client, "Data Analyst")
    db.execute(text("SET LOCAL ROLE ooad_api"))
    for url in ("", "/SIM-MS-0001", "/performance", "/timeline"):
        assert client.get(f"/api/v1/missions{url}", headers=headers).status_code == 200, url
