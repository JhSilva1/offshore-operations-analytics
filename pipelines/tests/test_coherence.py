"""The simulated tables must agree with each other and with the database rules."""

from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from ooad_pipelines.generators import catalog
from ooad_pipelines.generators.config import GeneratorConfig
from ooad_pipelines.generators.fuel_costs import fuel_cost


def _days_between(start: str, end: str) -> set[date]:
    first, last = date.fromisoformat(start), date.fromisoformat(end)
    return {first + timedelta(days=n) for n in range((last - first).days)}


# ------------------------------------------------------------------------------ fleet


def test_fleet_size_mix_and_simulated_codes(tables, config: GeneratorConfig) -> None:
    vessels = tables["vessels"]
    assert len(vessels) == 24
    mix = defaultdict(int)
    for vessel in vessels:
        mix[vessel["vessel_type_code"]] += 1
        assert vessel["code"].startswith("SIM-")
    assert dict(mix) == config.fleet_mix
    assert len({v["name"] for v in vessels}) == len(vessels)


def test_equipment_belongs_to_its_vessel(tables) -> None:
    vessel_codes = {v["code"] for v in tables["vessels"]}
    equipment = tables["equipment"]
    assert len(equipment) == 150
    assert len({e["code"] for e in equipment}) == 150
    for item in equipment:
        assert item["vessel_code"] in vessel_codes
        assert item["code"].startswith(item["vessel_code"] + "-")
        assert item["equipment_type_code"] in catalog.EQUIPMENT_TYPES


# --------------------------------------------------------------------------- missions


def test_missions_never_overlap_on_one_vessel(tables) -> None:
    by_vessel = defaultdict(list)
    for mission in tables["missions"]:
        if mission["status"] == "cancelled":
            continue  # the database rule ignores cancelled missions too
        start = mission["actual_start"] or mission["planned_start"]
        end = mission["actual_end"] or mission["planned_end"]
        by_vessel[mission["vessel_code"]].append((start, end))
    for spans in by_vessel.values():
        spans.sort()
        for (_, end), (next_start, _) in zip(spans, spans[1:], strict=False):
            assert end <= next_start


def test_mission_status_matches_the_export_moment(tables, config: GeneratorConfig) -> None:
    as_of = config.as_of
    for mission in tables["missions"]:
        assert mission["mission_type_code"] in catalog.MISSION_TYPES
        assert mission["planned_end"] > mission["planned_start"]
        match mission["status"]:
            case "completed":
                assert mission["actual_start"] < mission["actual_end"] <= as_of
                assert mission["actual_cost_usd"] is not None
            case "in_progress":
                assert mission["actual_start"] <= as_of and mission["actual_end"] is None
            case "planned":
                assert mission["planned_start"] >= as_of and mission["actual_start"] is None
            case "cancelled":
                assert mission["actual_start"] is None


def test_no_missions_or_fuel_during_dry_dock_or_after_lay_up(tables, facts) -> None:
    blocked = defaultdict(set)
    for code, (start, end) in facts["dry_dock"].items():
        blocked[code] |= _days_between(start, end)
    for code, start in facts["laid_up"].items():
        blocked[code] |= _days_between(start, "2026-12-01")
    assert blocked
    for record in tables["fuel_records"]:
        assert record["record_date"] not in blocked[record["vessel_code"]]
    for mission in tables["missions"]:
        if mission["status"] == "cancelled":
            continue
        days = _days_between(
            mission["planned_start"].date().isoformat(), mission["planned_end"].date().isoformat()
        )
        assert not days & blocked[mission["vessel_code"]], mission["code"]


# ------------------------------------------------------------------------------- fuel


def test_fuel_hours_fill_each_active_day(tables) -> None:
    hours = defaultdict(float)
    keys = set()
    for record in tables["fuel_records"]:
        key = (record["vessel_code"], record["record_date"], record["operating_mode"])
        assert key not in keys  # same uniqueness as the database
        keys.add(key)
        assert record["operating_mode"] in catalog.OPERATING_MODES
        assert 0 < record["operating_hours"] <= 24
        assert record["fuel_consumed_m3"] >= 0
        hours[key[:2]] += record["operating_hours"]
    assert all(abs(total - 24) < 0.05 for total in hours.values())


def test_one_vessel_burns_more_fuel_after_the_planted_date(tables, facts) -> None:
    deviation = facts["fuel_deviation"]
    start = date.fromisoformat(deviation["from_date"])
    before, after = [], []
    for record in tables["fuel_records"]:
        if record["vessel_code"] == deviation["vessel_code"] and record["operating_mode"] == "port":
            rate = record["fuel_consumed_m3"] / record["operating_hours"]
            (after if record["record_date"] >= start else before).append(rate)
    ratio = (sum(after) / len(after)) / (sum(before) / len(before))
    assert 1.12 < ratio < 1.24


# ------------------------------------------------------------------ equipment and orders


def test_maintenance_orders_follow_the_database_rules(tables, config: GeneratorConfig) -> None:
    orders = tables["maintenance_orders"]
    equipment = {e["code"] for e in tables["equipment"]}
    assert len({o["code"] for o in orders}) == len(orders)
    kinds = defaultdict(int)
    for order in orders:
        kinds[order["maintenance_type_code"]] += 1
        assert order["equipment_code"] in equipment
        if order["started_at"]:
            assert order["started_at"] >= order["opened_at"]
        if order["completed_at"]:
            assert order["started_at"] <= order["completed_at"] <= config.as_of
        assert (order["status"] == "completed") == (order["completed_at"] is not None)
        assert (order["maintenance_type_code"] == "CORRECTIVE") == bool(order["failure_mode"])
    assert kinds["CORRECTIVE"] == config.corrective_failures
    assert kinds["PREDICTIVE"] == 25
    assert kinds["PREVENTIVE"] > 200
    statuses = {o["status"] for o in orders}
    assert {"completed", "open"} <= statuses  # overdue work exists to be reported


def test_readings_are_unique_and_hours_only_go_up(tables) -> None:
    last_hours: dict[str, float] = {}
    seen = set()
    readings = sorted(tables["equipment_readings"], key=lambda r: r["recorded_at"])
    for reading in readings:
        key = (reading["equipment_code"], reading["recorded_at"])
        assert key not in seen
        seen.add(key)
        assert reading["vibration_mm_s"] >= 0
        previous = last_hours.get(reading["equipment_code"], 0.0)
        assert reading["operating_hours"] >= previous
        last_hours[reading["equipment_code"]] = reading["operating_hours"]
    flagged = sum(r["injected_anomaly"] for r in readings)
    assert 0 < flagged < len(readings) * 0.05


def test_no_readings_while_the_vessel_is_out_of_service(tables, facts) -> None:
    blocked = defaultdict(set)
    for code, (start, end) in facts["dry_dock"].items():
        blocked[code] |= _days_between(start, end)
    vessel_of = {e["code"]: e["vessel_code"] for e in tables["equipment"]}
    for reading in tables["equipment_readings"]:
        vessel = vessel_of[reading["equipment_code"]]
        assert reading["recorded_at"].date() not in blocked[vessel]


# ------------------------------------------------------------------------------ costs


def test_fuel_ledger_equals_fuel_records(tables) -> None:
    fuel_total = sum(
        fuel_cost(r["fuel_consumed_m3"], r["fuel_price_usd_per_m3"]) for r in tables["fuel_records"]
    )
    ledger = [r for r in tables["operational_costs"] if r["cost_category_code"] == "FUEL"]
    assert len(ledger) == len(tables["fuel_records"])
    assert sum(r["amount"] for r in ledger) == fuel_total


def test_maintenance_ledger_equals_completed_orders(tables) -> None:
    completed = {
        o["code"]: o["labor_cost"] + o["parts_cost"]
        for o in tables["maintenance_orders"]
        if o["status"] == "completed"
    }
    ledger = {
        r["maintenance_order_code"]: r["amount"]
        for r in tables["operational_costs"]
        if r["cost_category_code"] == "MAINTENANCE"
    }
    assert ledger == completed


def test_mission_costs_split_into_logistics_and_services(tables) -> None:
    ledger = defaultdict(Decimal)
    for row in tables["operational_costs"]:
        if row["cost_category_code"] in ("LOGISTICS", "SERVICES"):
            ledger[row["description"].split()[-1]] += row["amount"]
    for mission in tables["missions"]:
        if mission["actual_cost_usd"] is not None:
            assert ledger[mission["code"]] == mission["actual_cost_usd"]


def test_costs_and_budgets_are_valid(tables, config: GeneratorConfig) -> None:
    vessels = {v["code"] for v in tables["vessels"]}
    start = config.start
    end = config.end
    for row in tables["operational_costs"]:
        assert row["amount"] >= 0
        assert row["cost_category_code"] in catalog.COST_CATEGORIES
        assert row["vessel_code"] is None or row["vessel_code"] in vessels
        assert start <= row["incurred_on"] < end
        assert len(row["cost_center"]) <= 20
    budgets = tables["cost_budgets"]
    assert len(budgets) == 24 * len(catalog.COST_CATEGORIES) * config.months
    assert all(b["budget_month"].day == 1 and b["amount"] >= 0 for b in budgets)


def test_timestamps_are_timezone_aware_utc(tables) -> None:
    for mission in tables["missions"]:
        assert mission["planned_start"].tzinfo == UTC
    assert all(isinstance(r["recorded_at"], datetime) for r in tables["equipment_readings"][:50])
    assert tables["equipment_readings"][0]["recorded_at"].tzinfo == UTC
