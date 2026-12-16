"""Fuel endpoints against the real schema: summary, daily and monthly series equal to the
reference SQL, record list, CSV export, cost fields hidden from Viewer, permissions and audit."""

import csv
import io
from decimal import Decimal

import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.db.reference_queries import run_kpi, run_kpi_rows
from app.modules.audit.models import AuditLog
from tests.integration.conftest import auth_headers

pytestmark = pytest.mark.integration

YEAR = {"start": "2026-01-01", "end": "2027-01-01"}

SEED = """
INSERT INTO vessels (code, name, vessel_type_id, status, deadweight_t, fuel_capacity_m3,
                     crew_capacity, build_year, home_port)
SELECT v.code, v.name, t.id, 'operating', 4000, 900, 20, 2015, 'Base Alfa (fictitious)'
FROM (VALUES ('SIM-PSV-01', 'Test Petrel', 'PSV'), ('SIM-AHTS-01', 'Test Gannet', 'AHTS'))
     AS v(code, name, type)
JOIN vessel_types t ON t.code = v.type;

INSERT INTO missions (code, vessel_id, mission_type_id, status, planned_start, planned_end,
                      actual_start, actual_end, estimated_cost_usd, actual_cost_usd,
                      origin, destination)
SELECT 'SIM-MS-0001', v.id, t.id, 'completed', '2026-01-05T06:00Z', '2026-01-15T06:00Z',
       '2026-01-05T08:00Z', '2026-01-15T12:00Z', 50000, 52000, 'Base Alfa', 'Unit SS-01'
FROM vessels v, mission_types t
WHERE v.code = 'SIM-PSV-01' AND t.code = 'SUPPLY';

INSERT INTO fuel_records (vessel_id, mission_id, record_date, operating_mode, operating_hours,
                          fuel_consumed_m3, fuel_price_usd_per_m3, distance_nm)
SELECT v.id, m.id, f.day::date, f.mode, f.hours, f.m3, 700, f.nm
FROM (VALUES ('SIM-PSV-01', 'SIM-MS-0001', '2026-01-06', 'dp_operation', 24, 10.500, NULL),
             ('SIM-PSV-01', NULL, '2026-01-20', 'port', 24, 0.800, NULL),
             ('SIM-AHTS-01', NULL, '2026-02-03', 'transit', 10, 9.100, 120.0),
             ('SIM-AHTS-01', NULL, '2026-02-03', 'dp_operation', 14, 10.200, NULL))
     AS f(vessel, mission, day, mode, hours, m3, nm)
JOIN vessels v ON v.code = f.vessel
LEFT JOIN missions m ON m.code = f.mission
"""


@pytest.fixture
def data(db: Session, demo_users) -> None:
    for statement in SEED.split(";"):
        if statement.strip():
            db.execute(text(statement))
    db.commit()


def _params(vessel: str | None = None, start="2026-01-01", end="2027-01-01") -> dict:
    return {"period_start": start, "period_end": end, "vessel_code": vessel}


def _dec(value) -> Decimal | None:
    return None if value is None else Decimal(value)


def test_summary_equals_the_reference_sql(client, db, data) -> None:
    headers = auth_headers(client, "Viewer")  # fuel:read is enough
    response = client.get("/api/v1/fuel/summary", params=YEAR, headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert "Simulated data" in body["notice"]
    fuel = run_kpi(db, "fuel_consumption", **_params())
    co2 = run_kpi(db, "co2_emissions", **_params())
    totals = body["totals"]
    assert _dec(totals["fuel_consumed_m3"]) == fuel["fuel_consumed_m3"] == Decimal("30.600")
    assert _dec(totals["operating_hours"]) == Decimal("48.00")  # port hours left out
    assert _dec(totals["fuel_m3_per_operating_hour"]) == Decimal("0.6208")
    assert _dec(totals["co2_estimated_t"]) == co2["co2_estimated_t"] == Decimal("83.4")
    modes = {row["operating_mode"]: row for row in body["by_mode"]}
    assert list(modes) == ["transit", "dp_operation", "standby", "port"]
    assert _dec(modes["dp_operation"]["fuel_consumed_m3"]) == Decimal("20.700")
    assert _dec(modes["dp_operation"]["fuel_m3_per_hour"]) == Decimal("0.5447")
    assert _dec(modes["port"]["share_pct"]) == Decimal("2.61")
    assert modes["standby"]["fuel_m3_per_hour"] is None  # no hours in that mode


def test_summary_for_one_vessel_and_unknown_vessel(client, data) -> None:
    headers = auth_headers(client, "Data Analyst")
    one = client.get(
        "/api/v1/fuel/summary", params={**YEAR, "vessel_code": "SIM-AHTS-01"}, headers=headers
    )
    assert _dec(one.json()["totals"]["fuel_consumed_m3"]) == Decimal("19.300")
    missing = client.get(
        "/api/v1/fuel/summary", params={**YEAR, "vessel_code": "SIM-XXX-99"}, headers=headers
    )
    assert missing.status_code == 404


def test_daily_rows_equal_the_reference_sql(client, db, data) -> None:
    headers = auth_headers(client, "Viewer")
    response = client.get("/api/v1/fuel/daily", params=YEAR, headers=headers)
    assert response.status_code == 200, response.text
    days = response.json()["days"]
    assert [day["day"] for day in days] == ["2026-01-06", "2026-01-20", "2026-02-03"]
    expected = run_kpi_rows(db, "fuel_by_day", **_params())
    for day, row in zip(days, expected, strict=True):
        assert _dec(day["fuel_consumed_m3"]) == row["fuel_consumed_m3"]
        assert _dec(day["co2_estimated_t"]) == row["co2_estimated_t"]
    assert days[1]["fuel_m3_per_operating_hour"] is None  # a day in port only
    assert _dec(days[2]["fuel_m3_per_operating_hour"]) == Decimal("0.8042")


def test_daily_refuses_more_than_366_days(client, data) -> None:
    headers = auth_headers(client, "Viewer")
    response = client.get(
        "/api/v1/fuel/daily", params={"start": "2025-01-01", "end": "2027-01-01"}, headers=headers
    )
    assert response.status_code == 422
    assert "monthly" in response.json()["detail"]


def test_monthly_slices(client, db, data) -> None:
    headers = auth_headers(client, "Viewer")
    response = client.get(
        "/api/v1/fuel/monthly", params={"start": "2026-01-01", "end": "2026-04-01"}, headers=headers
    )
    assert response.status_code == 200, response.text
    months = response.json()["months"]
    assert [m["month"] for m in months] == ["2026-01-01", "2026-02-01", "2026-03-01"]
    assert [_dec(m["fuel_consumed_m3"]) for m in months] == [
        Decimal("11.300"), Decimal("19.300"), Decimal("0"),
    ]  # fmt: skip
    feb = run_kpi(db, "co2_emissions", **_params(start="2026-02-01", end="2026-03-01"))
    assert _dec(months[1]["co2_estimated_t"]) == feb["co2_estimated_t"]
    assert months[2]["fuel_m3_per_operating_hour"] is None


def test_invalid_period_is_422(client, data) -> None:
    headers = auth_headers(client, "Viewer")
    response = client.get(
        "/api/v1/fuel/summary", params={"start": "2026-05-01", "end": "2026-01-01"}, headers=headers
    )
    assert response.status_code == 422


def test_records_hide_price_and_cost_from_viewer(client, data) -> None:
    viewer = client.get("/api/v1/fuel/records", headers=auth_headers(client, "Viewer")).json()
    assert viewer["total"] == 4
    assert all(row["fuel_cost_usd"] is None for row in viewer["items"])
    assert all(row["fuel_price_usd_per_m3"] is None for row in viewer["items"])
    analyst = client.get(
        "/api/v1/fuel/records",
        params={"vessel_code": "SIM-PSV-01", "operating_mode": "dp_operation"},
        headers=auth_headers(client, "Data Analyst"),
    ).json()
    assert analyst["total"] == 1
    row = analyst["items"][0]
    assert row["mission_code"] == "SIM-MS-0001"
    assert _dec(row["fuel_cost_usd"]) == Decimal("7350.00")  # computed column: 10.5 x 700


def test_records_filters_and_sort(client, data) -> None:
    headers = auth_headers(client, "Viewer")
    newest = client.get("/api/v1/fuel/records", headers=headers).json()["items"]
    assert newest[0]["record_date"] == "2026-02-03"
    biggest = client.get(
        "/api/v1/fuel/records", params={"sort": "-fuel_consumed_m3"}, headers=headers
    ).json()["items"]
    assert _dec(biggest[0]["fuel_consumed_m3"]) == Decimal("10.500")
    in_february = client.get(
        "/api/v1/fuel/records", params={"start": "2026-02-01", "end": "2026-03-01"}, headers=headers
    ).json()
    assert in_february["total"] == 2
    bad = client.get("/api/v1/fuel/records", params={"sort": "price"}, headers=headers)
    assert bad.status_code == 422


def test_csv_export_needs_reports_export_and_is_audited(client, db, data) -> None:
    viewer = client.get("/api/v1/fuel/records/export.csv", headers=auth_headers(client, "Viewer"))
    assert viewer.status_code == 403
    response = client.get(
        "/api/v1/fuel/records/export.csv",
        params={"vessel_code": "SIM-AHTS-01"},
        headers=auth_headers(client, "Data Analyst"),
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    rows = list(csv.DictReader(io.StringIO(response.text)))
    assert len(rows) == 2
    assert {row["operating_mode"] for row in rows} == {"transit", "dp_operation"}
    assert rows[0]["fuel_price_usd_per_m3"] == "700.00"
    audit = db.scalars(
        select(AuditLog).where(AuditLog.action == "EXPORT", AuditLog.entity_type == "fuel_record")
    ).one()
    assert audit.changes["rows"] == 2


def test_fuel_needs_sign_in(client, data) -> None:
    assert client.get("/api/v1/fuel/summary").status_code == 401
