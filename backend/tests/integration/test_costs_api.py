"""Cost endpoints against the real schema: breakdowns that add up to the total, monthly cost
against budget, ledger lines, CSV export, the Viewer role kept out, and audit records."""

import csv
import io
from decimal import Decimal

import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.db.reference_queries import run_kpi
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

INSERT INTO fuel_records (vessel_id, record_date, operating_mode, operating_hours,
                          fuel_consumed_m3, fuel_price_usd_per_m3)
SELECT id, '2026-01-06', 'dp_operation', 24, 10.500, 700 FROM vessels WHERE code = 'SIM-PSV-01';

INSERT INTO operational_costs (vessel_id, cost_category_id, cost_center, incurred_on, amount,
                               description, source, fuel_record_id)
SELECT v.id, c.id, k.center, k.day::date, k.amount, k.note, k.source,
       CASE WHEN k.category = 'FUEL' THEN (SELECT id FROM fuel_records LIMIT 1) END
FROM (VALUES ('SIM-PSV-01', 'CREW', 'CC-PSV', '2026-01-31', 300000.00, 'Crew January', 'generated'),
             ('SIM-PSV-01', 'FUEL', 'CC-PSV', '2026-01-06', 7350.00, 'Fuel 6 Jan', 'generated'),
             ('SIM-AHTS-01', 'CREW', 'CC-AHTS', '2026-02-28', 350000.00, 'Crew February',
              'generated'),
             ('SIM-AHTS-01', 'MAINTENANCE', 'CC-AHTS', '2026-04-02', 1500.00, '=cmd|calc',
              'manual'),
             (NULL, 'OPERATIONS', 'CC-HQ', '2026-01-31', 25000.00, 'Head office', 'generated'))
     AS k(vessel, category, center, day, amount, note, source)
LEFT JOIN vessels v ON v.code = k.vessel
JOIN cost_categories c ON c.code = k.category;

INSERT INTO cost_budgets (vessel_id, cost_category_id, budget_month, amount)
SELECT v.id, c.id, b.month::date, b.amount
FROM (VALUES ('SIM-PSV-01', 'CREW', '2026-01-01', 280000.00),
             ('SIM-AHTS-01', 'CREW', '2026-02-01', 360000.00)) AS b(vessel, category, month, amount)
JOIN vessels v ON v.code = b.vessel
JOIN cost_categories c ON c.code = b.category
"""


@pytest.fixture
def data(db: Session, demo_users) -> None:
    for statement in SEED.split(";"):
        if statement.strip():
            db.execute(text(statement))
    db.commit()


def _dec(value) -> Decimal | None:
    return None if value is None else Decimal(value)


def test_viewer_has_no_access_to_costs(client, data) -> None:
    headers = auth_headers(client, "Viewer")
    for path in ("summary", "monthly", "lines", "lines/export.csv"):
        assert client.get(f"/api/v1/costs/{path}", headers=headers).status_code == 403


def test_summary_breakdowns_add_up_to_the_total(client, db, data) -> None:
    headers = auth_headers(client, "Data Analyst")
    response = client.get("/api/v1/costs/summary", params=YEAR, headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    total = run_kpi(
        db, "total_operating_cost", period_start="2026-01-01", period_end="2027-01-01",
        vessel_code=None,
    )["total_operating_cost_usd"]  # fmt: skip
    assert _dec(body["total_operating_cost_usd"]) == total == Decimal("683850.00")
    categories = body["by_category"]
    assert len(categories) == 7  # every category, also those without costs
    assert [c["category_code"] for c in categories[:4]] == [
        "CREW", "OPERATIONS", "FUEL", "MAINTENANCE",
    ]  # fmt: skip
    assert _dec(categories[0]["share_pct"]) == Decimal("95.05")
    vessels = body["by_vessel"]
    assert [v["vessel_code"] for v in vessels] == ["SIM-AHTS-01", "SIM-PSV-01", None]
    assert [c["cost_center"] for c in body["by_cost_center"]] == ["CC-AHTS", "CC-PSV", "CC-HQ"]
    for rows in (categories, vessels, body["by_cost_center"]):
        assert sum(_dec(row["amount_usd"]) for row in rows) == total


def test_summary_for_one_vessel_leaves_head_office_out(client, data) -> None:
    headers = auth_headers(client, "Operations Manager")
    body = client.get(
        "/api/v1/costs/summary", params={**YEAR, "vessel_code": "SIM-PSV-01"}, headers=headers
    ).json()
    assert _dec(body["total_operating_cost_usd"]) == Decimal("307350.00")
    assert [v["vessel_code"] for v in body["by_vessel"]] == ["SIM-PSV-01"]
    missing = client.get(
        "/api/v1/costs/summary", params={**YEAR, "vessel_code": "SIM-XXX-99"}, headers=headers
    )
    assert missing.status_code == 404


def test_monthly_cost_against_budget(client, data) -> None:
    headers = auth_headers(client, "Data Analyst")
    response = client.get(
        "/api/v1/costs/monthly",
        params={"start": "2026-01-01", "end": "2026-05-01"},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["budget_months_complete"] is True
    months = body["months"]
    assert [m["month"] for m in months] == ["2026-01-01", "2026-02-01", "2026-03-01", "2026-04-01"]
    january, february, march, april = months
    assert _dec(january["total_operating_cost_usd"]) == Decimal("332350.00")  # head office in
    assert _dec(january["actual_usd"]) == Decimal("307350.00")  # head office out
    assert _dec(january["budget_variance_pct"]) == Decimal("9.77")
    assert _dec(february["budget_variance_pct"]) == Decimal("-2.78")
    assert march["budget_variance_pct"] is None  # no budget: nothing to compare with
    assert _dec(april["actual_usd"]) == Decimal("1500.00")
    total = body["period_total"]
    assert (_dec(total["actual_usd"]), _dec(total["budget_usd"])) == (
        Decimal("658850.00"), Decimal("640000.00"),
    )  # fmt: skip
    assert _dec(total["budget_variance_pct"]) == Decimal("2.95")


def test_monthly_flags_partial_months(client, data) -> None:
    headers = auth_headers(client, "Data Analyst")
    body = client.get(
        "/api/v1/costs/monthly",
        params={"start": "2026-01-15", "end": "2026-03-01"},
        headers=headers,
    ).json()
    assert body["budget_months_complete"] is False
    assert body["months"][0]["month"] == "2026-01-15"


def test_lines_filters_and_sort(client, data) -> None:
    headers = auth_headers(client, "Maintenance Analyst")
    everything = client.get("/api/v1/costs/lines", headers=headers).json()
    assert everything["total"] == 5
    assert everything["items"][0]["incurred_on"] == "2026-04-02"  # newest first
    head_office = client.get(
        "/api/v1/costs/lines", params={"head_office": "true"}, headers=headers
    ).json()
    assert [line["cost_center"] for line in head_office["items"]] == ["CC-HQ"]
    assert head_office["items"][0]["vessel_code"] is None
    crew = client.get("/api/v1/costs/lines", params={"category": "CREW"}, headers=headers).json()
    assert crew["total"] == 2
    fuel = client.get("/api/v1/costs/lines", params={"category": "FUEL"}, headers=headers).json()
    assert fuel["items"][0]["from_fuel_record"] is True
    cheapest = client.get(
        "/api/v1/costs/lines", params={"sort": "amount", "source": "manual"}, headers=headers
    ).json()
    assert [_dec(line["amount"]) for line in cheapest["items"]] == [Decimal("1500.00")]
    assert (
        client.get("/api/v1/costs/lines", params={"category": "TAXES"}, headers=headers).status_code
        == 422
    )


def test_csv_export_is_safe_and_audited(client, db, data) -> None:
    response = client.get(
        "/api/v1/costs/lines/export.csv",
        params={"vessel_code": "SIM-AHTS-01"},
        headers=auth_headers(client, "Operations Manager"),
    )
    assert response.status_code == 200
    rows = list(csv.DictReader(io.StringIO(response.text)))
    assert len(rows) == 2
    descriptions = {row["description"] for row in rows}
    assert "'=cmd|calc" in descriptions  # a spreadsheet will not run it as a formula
    audit = db.scalars(
        select(AuditLog).where(
            AuditLog.action == "EXPORT", AuditLog.entity_type == "operational_cost"
        )
    ).one()
    assert audit.changes["rows"] == 2
    assert audit.changes["filters"] == {"vessel_code": "SIM-AHTS-01"}
