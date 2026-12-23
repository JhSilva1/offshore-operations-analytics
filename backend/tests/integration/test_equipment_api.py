"""Equipment endpoints against the real schema: list, detail with health, readings, CSV."""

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
                       operating_hours, criticality, status)
SELECT e.code, v.id, t.id, e.name, 'Nordvik Marine Works', '2015-01-01', e.hours, e.crit, e.status
FROM (VALUES
  ('SIM-PSV-01-ME1', 'SIM-PSV-01', 'MAIN_ENGINE', 'Main engine 1', 41000.5, 'critical',
   'operational'),
  ('SIM-PSV-01-PU1', 'SIM-PSV-01', 'PUMP', 'Fire and bilge pump 1', 9000.0, 'medium', 'degraded'),
  ('SIM-RSV-01-HY1', 'SIM-RSV-01', 'HYDRAULIC', 'Hydraulic power unit 1', 7000.0, 'high', 'failed')
) AS e(code, vessel, type, name, hours, crit, status)
JOIN vessels v ON v.code = e.vessel
JOIN equipment_types t ON t.code = e.type;

INSERT INTO equipment_readings (equipment_id, recorded_at, temperature_c, pressure_bar,
                                vibration_mm_s, operating_hours, injected_anomaly)
SELECT e.id, r.at::timestamptz, r.temp, r.pres, r.vib, r.hours, r.planted
FROM (VALUES
  ('SIM-PSV-01-ME1', '2026-09-01T10:00Z', 80.0, 4.5, 4.0, 40000.0, false),
  ('SIM-PSV-01-ME1', '2026-11-10T10:00Z', 81.0, 4.4, 4.2, 40900.0, false),
  ('SIM-PSV-01-ME1', '2026-11-29T10:00Z', 97.5, 4.4, 12.3, 41000.0, true),
  ('SIM-PSV-01-PU1', '2026-11-29T09:00Z', 45.0, 6.0, 3.0, 9000.0, false)
) AS r(code, at, temp, pres, vib, hours, planted)
JOIN equipment e ON e.code = r.code;

INSERT INTO equipment_anomalies (reading_id, equipment_id, recorded_at, kind, sensor, value,
                                 baseline, score, detector_version)
SELECT r.id, r.equipment_id, r.recorded_at, 'spike', 'vibration', 12.3, 4.1, 9.8, 'robust-z-1'
FROM equipment_readings r JOIN equipment e ON e.id = r.equipment_id
WHERE e.code = 'SIM-PSV-01-ME1' AND r.recorded_at = '2026-11-29T10:00Z';

INSERT INTO maintenance_orders (code, equipment_id, maintenance_type_id, priority, status, title,
                                opened_at, due_date)
SELECT 'SIM-MO-00001', e.id, t.id, 'high', 'open', 'Predictive check', '2026-11-29T12:00Z',
       '2026-12-04'
FROM equipment e JOIN maintenance_types t ON t.code = 'PREDICTIVE'
WHERE e.code = 'SIM-PSV-01-ME1'
"""


@pytest.fixture
def equipment(db: Session, demo_users) -> None:
    for statement in SEED.split(";"):
        if statement.strip():
            db.execute(text(statement))
    db.commit()


def _codes(response) -> list[str]:
    assert response.status_code == 200, response.text
    return [item["code"] for item in response.json()["items"]]


def test_list_filters_and_sort(client, equipment) -> None:
    headers = auth_headers(client, "Viewer")
    url = "/api/v1/equipment"
    assert len(_codes(client.get(url, headers=headers))) == 3
    assert _codes(client.get(url, params={"vessel_code": "SIM-PSV-01"}, headers=headers)) == [
        "SIM-PSV-01-ME1",
        "SIM-PSV-01-PU1",
    ]
    assert _codes(client.get(url, params={"equipment_type": "HYDRAULIC"}, headers=headers)) == [
        "SIM-RSV-01-HY1"
    ]
    assert _codes(client.get(url, params={"status": "degraded"}, headers=headers)) == [
        "SIM-PSV-01-PU1"
    ]
    assert _codes(client.get(url, params={"criticality": "critical"}, headers=headers)) == [
        "SIM-PSV-01-ME1"
    ]
    assert _codes(client.get(url, params={"search": "pump"}, headers=headers)) == ["SIM-PSV-01-PU1"]
    assert (
        _codes(client.get(url, params={"sort": "-operating_hours"}, headers=headers))[0]
        == "SIM-PSV-01-ME1"
    )
    item = client.get(url, params={"search": "ME1"}, headers=headers).json()["items"][0]
    assert (item["vessel_code"], item["equipment_type"]) == ("SIM-PSV-01", "MAIN_ENGINE")


def test_detail_flags_the_latest_reading_against_simulated_ranges(client, equipment) -> None:
    body = client.get(
        "/api/v1/equipment/SIM-PSV-01-ME1", headers=auth_headers(client, "Viewer")
    ).json()
    assert body["normal_ranges"]["temperature_max_c"] == "95.00"
    assert body["latest_reading"]["recorded_at"] == "2026-11-29T10:00:00Z"
    assert body["latest_reading"]["flags"] == {
        "temperature": "high",
        "pressure": "ok",
        "vibration": "high",
    }
    assert body["health"] == "warning"
    assert body["open_maintenance_orders"] == 1
    assert "injected_anomaly" not in body["latest_reading"]  # the answer key stays internal


def test_equipment_without_readings_has_no_data(client, equipment) -> None:
    body = client.get(
        "/api/v1/equipment/SIM-RSV-01-HY1", headers=auth_headers(client, "Viewer")
    ).json()
    assert (body["latest_reading"], body["health"]) == (None, "no_data")


def test_readings_default_to_the_thirty_days_before_the_latest(client, equipment) -> None:
    body = client.get(
        "/api/v1/equipment/SIM-PSV-01-ME1/readings", headers=auth_headers(client, "Viewer")
    ).json()
    times = [reading["recorded_at"] for reading in body["readings"]]
    assert times == ["2026-11-10T10:00:00Z", "2026-11-29T10:00:00Z"]  # September is outside
    assert body["truncated"] is False
    assert all("injected_anomaly" not in reading for reading in body["readings"])


def test_readings_window_and_limit(client, equipment) -> None:
    headers = auth_headers(client, "Viewer")
    url = "/api/v1/equipment/SIM-PSV-01-ME1/readings"
    window = {"start": "2026-08-01T00:00:00Z", "end": "2026-12-01T00:00:00Z"}
    assert len(client.get(url, params=window, headers=headers).json()["readings"]) == 3
    cut = client.get(url, params={**window, "limit": 2}, headers=headers).json()
    assert (len(cut["readings"]), cut["truncated"]) == (2, True)
    assert cut["readings"][0]["recorded_at"] == "2026-09-01T10:00:00Z"  # oldest first


@pytest.mark.parametrize(
    "params",
    [
        {"start": "2026-12-01T00:00:00Z", "end": "2026-11-01T00:00:00Z"},
        {"start": "2025-01-01T00:00:00Z", "end": "2026-12-01T00:00:00Z"},
        {"start": "2026-11-01T00:00:00", "end": "2026-12-01T00:00:00Z"},
        {"limit": 0},
    ],
)
def test_invalid_reading_windows_are_422(client, equipment, params) -> None:
    url = "/api/v1/equipment/SIM-PSV-01-ME1/readings"
    assert client.get(url, params=params, headers=auth_headers(client, "Viewer")).status_code == 422


def test_unknown_equipment_is_404(client, equipment) -> None:
    headers = auth_headers(client, "Viewer")
    assert client.get("/api/v1/equipment/SIM-PSV-01-XX9", headers=headers).status_code == 404
    assert (
        client.get("/api/v1/equipment/SIM-PSV-01-XX9/readings", headers=headers).status_code == 404
    )


def test_csv_export_and_audit(client, equipment, db) -> None:
    response = client.get(
        "/api/v1/equipment/export.csv",
        params={"vessel_code": "SIM-PSV-01"},
        headers=auth_headers(client, "Maintenance Analyst"),
    )
    assert response.status_code == 200
    rows = list(csv.DictReader(io.StringIO(response.text)))
    assert [row["code"] for row in rows] == ["SIM-PSV-01-ME1", "SIM-PSV-01-PU1"]
    entry = db.scalars(select(AuditLog).where(AuditLog.action == "EXPORT")).one()
    assert (entry.entity_type, entry.changes["rows"]) == ("equipment", 2)
    viewer = client.get("/api/v1/equipment/export.csv", headers=auth_headers(client, "Viewer"))
    assert viewer.status_code == 403


def test_anonymous_is_401(client, equipment) -> None:
    assert client.get("/api/v1/equipment").status_code == 401


def test_equipment_works_with_the_api_database_role(client, equipment, db) -> None:
    headers = auth_headers(client, "Data Analyst")
    db.execute(text("SET LOCAL ROLE ooad_api"))
    for url in (
        "/api/v1/equipment",
        "/api/v1/equipment/SIM-PSV-01-ME1",
        "/api/v1/equipment/SIM-PSV-01-ME1/readings",
        "/api/v1/equipment/SIM-PSV-01-ME1/anomalies",
        "/api/v1/equipment/export.csv",
    ):
        assert client.get(url, headers=headers).status_code == 200, url


def test_detail_counts_the_flags_of_the_last_thirty_days(client, equipment) -> None:
    headers = auth_headers(client, "Viewer")
    engine = client.get("/api/v1/equipment/SIM-PSV-01-ME1", headers=headers).json()
    pump = client.get("/api/v1/equipment/SIM-PSV-01-PU1", headers=headers).json()
    idle = client.get("/api/v1/equipment/SIM-RSV-01-HY1", headers=headers).json()
    assert (engine["anomalies_last_30_days"], pump["anomalies_last_30_days"]) == (1, 0)
    assert idle["anomalies_last_30_days"] == 0  # no readings at all


def test_anomalies_follow_the_reading_window(client, equipment) -> None:
    headers = auth_headers(client, "Viewer")
    url = "/api/v1/equipment/SIM-PSV-01-ME1/anomalies"

    body = client.get(url, headers=headers).json()
    assert body["detector_version"] == "robust-z-1"
    assert body["anomalies"] == [
        {
            "recorded_at": "2026-11-29T10:00:00Z",
            "kind": "spike",
            "sensor": "vibration",
            "value": "12.30",
            "baseline": "4.10",
            "score": "9.80",
        }
    ]
    assert body["truncated"] is False
    assert "injected_anomaly" not in body["anomalies"][0]

    earlier = {"start": "2026-09-01T00:00:00Z", "end": "2026-10-01T00:00:00Z"}
    empty = client.get(url, params=earlier, headers=headers).json()
    assert (empty["anomalies"], empty["detector_version"]) == ([], None)

    bad = {"start": "2026-10-01T00:00:00Z", "end": "2026-09-01T00:00:00Z"}
    assert client.get(url, params=bad, headers=headers).status_code == 422
    unknown = "/api/v1/equipment/SIM-PSV-01-XX9/anomalies"
    assert client.get(unknown, headers=headers).status_code == 404
    assert client.get(url).status_code == 401
