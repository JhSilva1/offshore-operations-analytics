"""Fleet endpoints against the real schema: list, filters, detail, create, update, CSV export,
permissions per role and audit records."""

import csv
import io

import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.modules.audit.models import AuditLog
from app.modules.fleet.models import Vessel
from tests.integration.conftest import auth_headers

pytestmark = pytest.mark.integration

SEED = """
INSERT INTO vessels (code, name, vessel_type_id, status, deadweight_t, fuel_capacity_m3,
                     crew_capacity, build_year, home_port, is_active)
SELECT v.code, v.name, t.id, v.status, v.dwt, 900, 20, v.year, 'Base Alfa (fictitious)', v.active
FROM (VALUES ('SIM-PSV-01', 'Austral Petrel', 'PSV', 'operating', 4100, 2012, true),
             ('SIM-PSV-02', 'Boreal Gannet', 'PSV', 'standby', 3900, 2018, true),
             ('SIM-AHTS-01', 'Coral Skua', 'AHTS', 'inactive', 3200, 2009, false))
     AS v(code, name, type, status, dwt, year, active)
JOIN vessel_types t ON t.code = v.type;

INSERT INTO equipment (code, vessel_id, equipment_type_id, name, manufacturer, installed_on,
                       criticality)
SELECT e.code, v.id, t.id, 'Main engine', 'Nordvik Marine Works', '2012-01-01', 'critical'
FROM (VALUES ('SIM-PSV-01-ME1'), ('SIM-PSV-01-ME2')) AS e(code)
JOIN vessels v ON v.code = 'SIM-PSV-01'
JOIN equipment_types t ON t.code = 'MAIN_ENGINE';

INSERT INTO maintenance_orders (code, equipment_id, maintenance_type_id, priority, status, title,
                                opened_at, due_date)
SELECT 'SIM-MO-00001', e.id, t.id, 'high', 'open', 'Preventive service', '2026-11-20T08:00Z',
       '2026-12-04'
FROM equipment e JOIN maintenance_types t ON t.code = 'PREVENTIVE'
WHERE e.code = 'SIM-PSV-01-ME1';

INSERT INTO missions (code, vessel_id, mission_type_id, status, planned_start, planned_end,
                      actual_start, estimated_cost_usd, origin, destination)
SELECT 'SIM-MS-0001', v.id, t.id, 'in_progress', '2026-12-10T06:00Z', '2026-12-20T06:00Z',
       '2026-12-10T07:00Z', 60000, 'Base Alfa', 'Unit FPSO-01'
FROM vessels v JOIN mission_types t ON t.code = 'SUPPLY'
WHERE v.code = 'SIM-PSV-01'
"""

NEW_VESSEL = {
    "code": "SIM-PSV-11",
    "name": "Pelagic Tern",
    "vessel_type": "PSV",
    "deadweight_t": "4200.00",
    "fuel_capacity_m3": "950.00",
    "crew_capacity": 22,
    "build_year": 2014,
    "home_port": "Base Bravo (fictitious)",
}


@pytest.fixture
def fleet(db: Session, demo_users) -> None:
    for statement in SEED.split(";"):
        if statement.strip():
            db.execute(text(statement))
    db.commit()


def _codes(response) -> list[str]:
    assert response.status_code == 200, response.text
    return [item["code"] for item in response.json()["items"]]


def test_list_with_filters_search_sort_and_pages(client, fleet) -> None:
    headers = auth_headers(client, "Viewer")
    url = "/api/v1/vessels"
    assert _codes(client.get(url, headers=headers)) == ["SIM-AHTS-01", "SIM-PSV-01", "SIM-PSV-02"]
    assert _codes(client.get(url, params={"vessel_type": "PSV"}, headers=headers)) == [
        "SIM-PSV-01",
        "SIM-PSV-02",
    ]
    assert _codes(client.get(url, params={"status": "inactive"}, headers=headers)) == [
        "SIM-AHTS-01"
    ]
    assert _codes(client.get(url, params={"search": "gannet"}, headers=headers)) == ["SIM-PSV-02"]
    assert _codes(client.get(url, params={"sort": "-build_year"}, headers=headers)) == [
        "SIM-PSV-02",
        "SIM-PSV-01",
        "SIM-AHTS-01",
    ]
    page = client.get(url, params={"page": 2, "page_size": 2}, headers=headers).json()
    assert (page["total"], page["pages"], [i["code"] for i in page["items"]]) == (
        3,
        2,
        ["SIM-PSV-02"],
    )


@pytest.mark.parametrize(
    "params",
    [{"sort": "password_hash"}, {"status": "sunk"}, {"vessel_type": "TANKER"}, {"page_size": 500}],
)
def test_invalid_list_parameters_are_422(client, fleet, params) -> None:
    response = client.get("/api/v1/vessels", params=params, headers=auth_headers(client, "Viewer"))
    assert response.status_code == 422


def test_search_wildcards_are_literal(client, fleet) -> None:
    headers = auth_headers(client, "Viewer")
    assert _codes(client.get("/api/v1/vessels", params={"search": "%"}, headers=headers)) == []


def test_detail_has_counts_and_current_mission(client, fleet) -> None:
    body = client.get("/api/v1/vessels/SIM-PSV-01", headers=auth_headers(client, "Viewer")).json()
    assert body["vessel_type"] == "PSV"
    assert body["vessel_type_name"] == "Platform Supply Vessel"
    assert (body["equipment_count"], body["open_maintenance_orders"]) == (2, 1)
    assert body["current_mission"]["code"] == "SIM-MS-0001"
    assert (
        client.get("/api/v1/vessels/SIM-PSV-99", headers=auth_headers(client, "Viewer")).status_code
        == 404
    )


def test_operations_manager_creates_a_vessel_and_it_is_audited(client, fleet, db) -> None:
    response = client.post(
        "/api/v1/vessels", json=NEW_VESSEL, headers=auth_headers(client, "Operations Manager")
    )
    assert response.status_code == 201, response.text
    assert response.headers["location"] == "/api/v1/vessels/SIM-PSV-11"
    body = response.json()
    assert (body["status"], body["is_active"], body["equipment_count"]) == ("standby", True, 0)
    entry = db.scalars(
        select(AuditLog).where(AuditLog.action == "CREATE", AuditLog.entity_type == "vessel")
    ).one()
    assert entry.changes["code"] == {"before": None, "after": "SIM-PSV-11"}
    assert entry.changes["deadweight_t"] == {"before": None, "after": "4200.00"}


@pytest.mark.parametrize("role", ["Viewer", "Data Analyst", "Maintenance Analyst"])
def test_roles_without_vessels_write_get_403(client, fleet, role) -> None:
    headers = auth_headers(client, role)
    assert client.post("/api/v1/vessels", json=NEW_VESSEL, headers=headers).status_code == 403
    patch = client.patch("/api/v1/vessels/SIM-PSV-01", json={"status": "standby"}, headers=headers)
    assert patch.status_code == 403  # ROADMAP: "a Viewer gets 403 when trying to edit a vessel"


@pytest.mark.parametrize(
    ("change", "status_code"),
    [
        ({"code": "SIM-PSV-01"}, 409),  # code already used
        ({"name": "austral petrel"}, 409),  # name already used, any letter case
        ({"code": "PSV-11"}, 422),  # not a simulated code
        ({"build_year": 1975}, 422),
        ({"deadweight_t": "0"}, 422),
        ({"vessel_type": "TANKER"}, 422),
        ({"owner": "Real Company"}, 422),  # unknown fields are refused
    ],
)
def test_create_validation(client, fleet, change, status_code) -> None:
    body = {**NEW_VESSEL, **change}
    response = client.post(
        "/api/v1/vessels", json=body, headers=auth_headers(client, "Administrator")
    )
    assert response.status_code == status_code, response.text


def test_update_changes_only_sent_fields_and_audits_them(client, fleet, db) -> None:
    response = client.patch(
        "/api/v1/vessels/SIM-PSV-02",
        json={"status": "inactive", "crew_capacity": 18},
        headers=auth_headers(client, "Operations Manager"),
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["status"], body["is_active"], body["crew_capacity"], body["name"]) == (
        "inactive",
        False,
        18,
        "Boreal Gannet",
    )
    entry = db.scalars(select(AuditLog).where(AuditLog.action == "UPDATE")).one()
    assert entry.changes == {
        "status": {"before": "standby", "after": "inactive"},
        "is_active": {"before": True, "after": False},
        "crew_capacity": {"before": 20, "after": 18},
    }


def test_update_errors(client, fleet) -> None:
    headers = auth_headers(client, "Administrator")
    url = "/api/v1/vessels/SIM-PSV-02"
    assert client.patch(url, json={"name": "Austral Petrel"}, headers=headers).status_code == 409
    assert client.patch(url, json={"code": "SIM-PSV-77"}, headers=headers).status_code == 422
    assert client.patch(url, json={"name": None}, headers=headers).status_code == 422
    assert (
        client.patch(
            "/api/v1/vessels/SIM-PSV-99", json={"crew_capacity": 5}, headers=headers
        ).status_code
        == 404
    )


def test_no_change_writes_no_audit_row(client, fleet, db) -> None:
    client.patch(
        "/api/v1/vessels/SIM-PSV-02",
        json={"status": "standby"},
        headers=auth_headers(client, "Administrator"),
    )
    assert db.scalars(select(AuditLog).where(AuditLog.action == "UPDATE")).all() == []


def test_csv_export_is_filtered_safe_and_audited(client, fleet, db) -> None:
    vessel = db.scalars(select(Vessel).where(Vessel.code == "SIM-PSV-02")).one()
    vessel.home_port = '=HYPERLINK("http://example.com")'  # a cell that would run as a formula
    db.commit()
    response = client.get(
        "/api/v1/vessels/export.csv",
        params={"vessel_type": "PSV"},
        headers=auth_headers(client, "Data Analyst"),
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert 'filename="vessels.csv"' in response.headers["content-disposition"]
    rows = list(csv.DictReader(io.StringIO(response.text)))
    assert [row["code"] for row in rows] == ["SIM-PSV-01", "SIM-PSV-02"]
    assert rows[1]["home_port"] == '\'=HYPERLINK("http://example.com")'
    entry = db.scalars(select(AuditLog).where(AuditLog.action == "EXPORT")).one()
    assert entry.changes == {
        "filters": {"vessel_type": "PSV", "sort": "code", "descending": False},
        "rows": 2,
    }


def test_viewer_cannot_export(client, fleet) -> None:
    response = client.get("/api/v1/vessels/export.csv", headers=auth_headers(client, "Viewer"))
    assert response.status_code == 403
    assert response.json()["detail"].endswith("reports:export")


def test_fleet_works_with_the_api_database_role(client, fleet, db) -> None:
    headers = auth_headers(client, "Operations Manager")
    db.execute(text("SET LOCAL ROLE ooad_api"))
    assert client.get("/api/v1/vessels", headers=headers).status_code == 200
    assert client.post("/api/v1/vessels", json=NEW_VESSEL, headers=headers).status_code == 201
    patch = client.patch(
        "/api/v1/vessels/SIM-PSV-11", json={"status": "operating"}, headers=headers
    )
    assert patch.status_code == 200
    assert client.get("/api/v1/vessels/export.csv", headers=headers).status_code == 200
