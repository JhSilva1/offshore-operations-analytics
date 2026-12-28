"""Reference SQL of each KPI (analytics/sql/kpi/) against an independent calculation.

The SQL runs on the database loaded by the ETL. The expected value is computed in Python
(pandas and Decimal) from the same accepted rows, without SQL. If both agree, the formula in
docs/kpi-catalog.md is implemented as written.
"""

from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pandas as pd
import psycopg
import pytest

from ooad_pipelines.kpi import KPI_SQL, run_all, run_query, run_rows

pytestmark = pytest.mark.integration

SCENARIOS = [
    pytest.param(date(2025, 12, 1), date(2026, 12, 1), None, id="year-fleet"),
    pytest.param(date(2026, 3, 1), date(2026, 4, 1), None, id="march-fleet"),
    pytest.param(date(2025, 12, 1), date(2026, 12, 1), "SIM-PSV-03", id="year-one-vessel"),
]


def run_kpi(settings, name: str, **params) -> dict:
    with psycopg.connect(**settings.connect_kwargs()) as connection:
        return run_query(connection, KPI_SQL / f"{name}.sql", params)


def _round(value: Decimal, places: str) -> Decimal:
    return value.quantize(Decimal(places), rounding=ROUND_HALF_UP)


def _utc(day: date) -> datetime:
    return datetime(day.year, day.month, day.day, tzinfo=UTC)


def _ts(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series.where(series != ""), utc=True, format="ISO8601")


def _dec(series: pd.Series) -> list[Decimal]:
    return [Decimal(v) for v in series if v != ""]


@pytest.fixture(scope="module")
def frames(loaded) -> dict[str, pd.DataFrame]:
    return {table: result.clean for table, result in loaded.results.items()}


def _vessel_codes(frames, vessel):
    return {vessel} if vessel else set(frames["vessels"]["code"])


def _equipment_vessel(frames) -> dict[str, str]:
    equipment = frames["equipment"]
    return dict(zip(equipment["code"], equipment["vessel_code"], strict=True))


@pytest.mark.parametrize(("start", "end", "vessel"), SCENARIOS)
def test_fleet_utilization(etl_settings, frames, start, end, vessel) -> None:
    missions = frames["missions"]
    missions = missions[
        missions["status"].isin(["completed", "in_progress"])
        & missions["vessel_code"].isin(_vessel_codes(frames, vessel))
    ]
    begin = _ts(missions["actual_start"])
    finish = _ts(missions["actual_end"]).fillna(_ts(missions["planned_end"]))
    overlap = (finish.clip(upper=_utc(end)) - begin.clip(lower=_utc(start))).dt.total_seconds()
    hours = overlap.clip(lower=0).sum() / 3600
    available = len(_vessel_codes(frames, vessel)) * (end - start).days * 24
    row = run_kpi(
        etl_settings, "fleet_utilization", period_start=start, period_end=end, vessel_code=vessel
    )
    assert float(row["mission_hours"]) == pytest.approx(hours, abs=0.051)
    assert float(row["fleet_utilization_pct"]) == pytest.approx(100 * hours / available, abs=0.051)
    assert 0 < row["fleet_utilization_pct"] <= 100


@pytest.mark.parametrize(("start", "end", "vessel"), SCENARIOS)
def test_total_operating_cost(etl_settings, frames, start, end, vessel) -> None:
    costs = frames["operational_costs"]
    in_period = (costs["incurred_on"] >= start.isoformat()) & (
        costs["incurred_on"] < end.isoformat()
    )
    if vessel:
        in_period &= costs["vessel_code"] == vessel
    expected = sum(_dec(costs.loc[in_period, "amount"]), Decimal(0))
    row = run_kpi(
        etl_settings, "total_operating_cost", period_start=start, period_end=end, vessel_code=vessel
    )
    assert row["total_operating_cost_usd"] == expected


@pytest.mark.parametrize(("start", "end", "vessel"), SCENARIOS)
def test_budget_variance(etl_settings, frames, start, end, vessel) -> None:
    codes = _vessel_codes(frames, vessel)
    costs = frames["operational_costs"]
    actual_rows = (
        (costs["incurred_on"] >= start.isoformat())
        & (costs["incurred_on"] < end.isoformat())
        & costs["vessel_code"].isin(codes)
    )
    budgets = frames["cost_budgets"]
    budget_rows = (
        (budgets["budget_month"] >= start.isoformat())
        & (budgets["budget_month"] < end.isoformat())
        & budgets["vessel_code"].isin(codes)
    )
    actual = sum(_dec(costs.loc[actual_rows, "amount"]), Decimal(0))
    budget = sum(_dec(budgets.loc[budget_rows, "amount"]), Decimal(0))
    row = run_kpi(
        etl_settings, "budget_variance", period_start=start, period_end=end, vessel_code=vessel
    )
    assert (row["actual_usd"], row["budget_usd"]) == (actual, budget)
    assert row["budget_variance_pct"] == _round(100 * (actual - budget) / budget, "0.01")


@pytest.mark.parametrize(("start", "end", "vessel"), SCENARIOS)
def test_fuel_consumption_and_co2(etl_settings, frames, start, end, vessel) -> None:
    fuel = frames["fuel_records"]
    rows = (
        (fuel["record_date"] >= start.isoformat())
        & (fuel["record_date"] < end.isoformat())
        & fuel["vessel_code"].isin(_vessel_codes(frames, vessel))
    )
    at_sea = rows & (fuel["operating_mode"] != "port")
    total = sum(_dec(fuel.loc[rows, "fuel_consumed_m3"]), Decimal(0))
    sea_fuel = sum(_dec(fuel.loc[at_sea, "fuel_consumed_m3"]), Decimal(0))
    sea_hours = sum(_dec(fuel.loc[at_sea, "operating_hours"]), Decimal(0))
    params = {"period_start": start, "period_end": end, "vessel_code": vessel}
    row = run_kpi(etl_settings, "fuel_consumption", **params)
    assert row["fuel_consumed_m3"] == total
    assert row["operating_hours"] == sea_hours
    assert row["fuel_m3_per_operating_hour"] == _round(sea_fuel / sea_hours, "0.0001")
    co2 = run_kpi(etl_settings, "co2_emissions", **params)
    assert co2["co2_estimated_t"] == _round(total * Decimal("0.85") * Decimal("3.206"), "0.1")


@pytest.mark.parametrize(("start", "end", "vessel"), SCENARIOS)
def test_mtbf(etl_settings, frames, start, end, vessel) -> None:
    owner = _equipment_vessel(frames)
    codes = _vessel_codes(frames, vessel)
    readings = frames["equipment_readings"]
    at = _ts(readings["recorded_at"])
    rows = (
        (at >= _utc(start)) & (at < _utc(end)) & readings["equipment_code"].map(owner).isin(codes)
    )
    run_hours = Decimal(0)
    for _, group in readings[rows].groupby("equipment_code"):
        values = [Decimal(v) for v in group["operating_hours"]]
        run_hours += max(values) - min(values)
    orders = frames["maintenance_orders"]
    opened = _ts(orders["opened_at"])
    failures = int(
        (
            (orders["maintenance_type_code"] == "CORRECTIVE")
            & (opened >= _utc(start))
            & (opened < _utc(end))
            & orders["equipment_code"].map(owner).isin(codes)
        ).sum()
    )
    row = run_kpi(etl_settings, "mtbf", period_start=start, period_end=end, vessel_code=vessel)
    assert (row["run_hours"], row["failures"]) == (run_hours, failures)
    expected = _round(run_hours / failures, "0.1") if failures else None
    assert row["mtbf_h"] == expected


@pytest.mark.parametrize(("start", "end", "vessel"), SCENARIOS)
def test_mttr(etl_settings, frames, start, end, vessel) -> None:
    owner = _equipment_vessel(frames)
    orders = frames["maintenance_orders"]
    completed = _ts(orders["completed_at"])
    rows = (
        (orders["maintenance_type_code"] == "CORRECTIVE")
        & (orders["status"] == "completed")
        & (completed >= _utc(start))
        & (completed < _utc(end))
        & orders["equipment_code"].map(owner).isin(_vessel_codes(frames, vessel))
    )
    downtime = _dec(orders.loc[rows, "downtime_hours"])
    row = run_kpi(etl_settings, "mttr", period_start=start, period_end=end, vessel_code=vessel)
    assert row["repairs"] == len(downtime)
    expected = _round(sum(downtime, Decimal(0)) / len(downtime), "0.1") if downtime else None
    assert row["mttr_h"] == expected


@pytest.mark.parametrize(("start", "end", "vessel"), SCENARIOS)
def test_maintenance_compliance(etl_settings, frames, start, end, vessel) -> None:
    owner = _equipment_vessel(frames)
    orders = frames["maintenance_orders"]
    due = (
        (orders["maintenance_type_code"] == "PREVENTIVE")
        & (orders["due_date"] >= start.isoformat())
        & (orders["due_date"] < end.isoformat())
        & orders["equipment_code"].map(owner).isin(_vessel_codes(frames, vessel))
    )
    done_day = _ts(orders["completed_at"]).dt.strftime("%Y-%m-%d")
    on_time = due & (orders["status"] == "completed") & (done_day <= orders["due_date"])
    row = run_kpi(
        etl_settings,
        "maintenance_compliance",
        period_start=start,
        period_end=end,
        vessel_code=vessel,
    )
    assert (row["orders_due"], row["completed_on_time"]) == (int(due.sum()), int(on_time.sum()))
    if due.sum():
        expected = _round(Decimal(100) * int(on_time.sum()) / int(due.sum()), "0.1")
        assert row["maintenance_compliance_pct"] == expected


@pytest.mark.parametrize("vessel", [None, "SIM-PSV-03"])
def test_overdue_orders(etl_settings, frames, vessel) -> None:
    owner = _equipment_vessel(frames)
    orders = frames["maintenance_orders"]
    as_of = date(2026, 12, 1)
    expected = int(
        (
            orders["status"].isin(["open", "scheduled", "in_progress"])
            & (orders["due_date"] != "")
            & (orders["due_date"] < as_of.isoformat())
            & orders["equipment_code"].map(owner).isin(_vessel_codes(frames, vessel))
        ).sum()
    )
    row = run_kpi(etl_settings, "overdue_orders", as_of=as_of, vessel_code=vessel)
    assert row["overdue_orders"] == expected
    if vessel is None:
        assert expected > 0  # the generator leaves some preventive work overdue on purpose


def test_command_runs_every_query_read_only(etl_settings) -> None:
    params = {
        "period_start": date(2025, 12, 1),
        "period_end": date(2026, 12, 1),
        "vessel_code": None,
        "as_of": date(2026, 12, 1),
    }
    results = run_all(etl_settings, params)
    assert set(results) == {path.stem for path in KPI_SQL.glob("*.sql")}
    assert results["mtbf"]["failures"] == 45
    assert results["reliability_by_equipment"]["rows"] == 150
    assert results["fuel_by_mode"]["rows"] == 4
    assert results["cost_by_category"]["rows"] == 7


@pytest.mark.parametrize(("start", "end", "vessel"), SCENARIOS)
def test_reliability_by_equipment_adds_up_to_the_fleet(etl_settings, frames, start, end, vessel):
    params = {"period_start": start, "period_end": end, "vessel_code": vessel}
    with psycopg.connect(**etl_settings.connect_kwargs()) as connection:
        rows = run_rows(connection, KPI_SQL / "reliability_by_equipment.sql", params)
    mtbf = run_kpi(etl_settings, "mtbf", **params)
    mttr = run_kpi(etl_settings, "mttr", **params)
    owner = _equipment_vessel(frames)
    expected_items = sum(1 for code in owner if owner[code] in _vessel_codes(frames, vessel))
    assert len(rows) == expected_items  # every item, also those without failures
    assert sum(row["run_hours"] for row in rows) == mtbf["run_hours"]
    assert sum(row["failures"] for row in rows) == mtbf["failures"]
    assert sum(row["repairs"] for row in rows) == mttr["repairs"]
    failures = [row["failures"] for row in rows]
    assert failures == sorted(failures, reverse=True)  # most failures first
    for row in rows:
        if row["failures"]:
            assert row["mtbf_h"] == _round(row["run_hours"] / row["failures"], "0.1")
        else:
            assert row["mtbf_h"] is None


def _rows(settings, name: str, **params) -> list[dict]:
    with psycopg.connect(**settings.connect_kwargs()) as connection:
        return run_rows(connection, KPI_SQL / f"{name}.sql", params)


@pytest.mark.parametrize(("start", "end", "vessel"), SCENARIOS)
def test_fuel_by_day_matches_the_kpis_day_by_day(etl_settings, frames, start, end, vessel):
    params = {"period_start": start, "period_end": end, "vessel_code": vessel}
    rows = _rows(etl_settings, "fuel_by_day", **params)
    fuel = frames["fuel_records"]
    in_period = (
        (fuel["record_date"] >= start.isoformat())
        & (fuel["record_date"] < end.isoformat())
        & fuel["vessel_code"].isin(_vessel_codes(frames, vessel))
    )
    days = sorted(set(fuel.loc[in_period, "record_date"]))
    assert [row["day"].isoformat() for row in rows] == days
    total = run_kpi(etl_settings, "fuel_consumption", **params)
    assert sum(row["fuel_consumed_m3"] for row in rows) == total["fuel_consumed_m3"]
    assert sum(row["operating_hours"] for row in rows) == total["operating_hours"]
    for row in (rows[0], rows[len(rows) // 2], rows[-1]):
        one_day = {**params, "period_start": row["day"], "period_end": row["day"] + timedelta(1)}
        fuel_kpi = run_kpi(etl_settings, "fuel_consumption", **one_day)
        co2_kpi = run_kpi(etl_settings, "co2_emissions", **one_day)
        assert row["fuel_consumed_m3"] == fuel_kpi["fuel_consumed_m3"]
        assert row["fuel_m3_per_operating_hour"] == fuel_kpi["fuel_m3_per_operating_hour"]
        assert row["co2_estimated_t"] == co2_kpi["co2_estimated_t"]


@pytest.mark.parametrize(("start", "end", "vessel"), SCENARIOS)
def test_fuel_by_mode(etl_settings, frames, start, end, vessel) -> None:
    params = {"period_start": start, "period_end": end, "vessel_code": vessel}
    rows = _rows(etl_settings, "fuel_by_mode", **params)
    assert [row["operating_mode"] for row in rows] == ["transit", "dp_operation", "standby", "port"]
    fuel = frames["fuel_records"]
    in_period = (
        (fuel["record_date"] >= start.isoformat())
        & (fuel["record_date"] < end.isoformat())
        & fuel["vessel_code"].isin(_vessel_codes(frames, vessel))
    )
    for row in rows:
        mode = in_period & (fuel["operating_mode"] == row["operating_mode"])
        assert row["fuel_consumed_m3"] == sum(_dec(fuel.loc[mode, "fuel_consumed_m3"]), Decimal(0))
        assert row["operating_hours"] == sum(_dec(fuel.loc[mode, "operating_hours"]), Decimal(0))
    total = run_kpi(etl_settings, "fuel_consumption", **params)
    assert sum(row["fuel_consumed_m3"] for row in rows) == total["fuel_consumed_m3"]
    at_sea = sum(row["operating_hours"] for row in rows if row["operating_mode"] != "port")
    assert at_sea == total["operating_hours"]
    assert abs(sum(row["share_pct"] for row in rows) - 100) <= Decimal("0.02")


@pytest.mark.parametrize(("start", "end", "vessel"), SCENARIOS)
def test_cost_breakdowns_add_up_to_the_total(etl_settings, frames, start, end, vessel) -> None:
    params = {"period_start": start, "period_end": end, "vessel_code": vessel}
    total = run_kpi(etl_settings, "total_operating_cost", **params)["total_operating_cost_usd"]
    costs = frames["operational_costs"]
    in_period = (costs["incurred_on"] >= start.isoformat()) & (
        costs["incurred_on"] < end.isoformat()
    )
    if vessel:
        in_period &= costs["vessel_code"] == vessel

    by_category = _rows(etl_settings, "cost_by_category", **params)
    assert len(by_category) == 7  # every category, also those without costs
    for row in by_category:
        rows = in_period & (costs["cost_category_code"] == row["category_code"])
        assert row["amount_usd"] == sum(_dec(costs.loc[rows, "amount"]), Decimal(0))
    amounts = [row["amount_usd"] for row in by_category]
    assert amounts == sorted(amounts, reverse=True)

    by_vessel = _rows(etl_settings, "cost_by_vessel", **params)
    head_office = [row for row in by_vessel if row["vessel_code"] is None]
    assert len(head_office) == (0 if vessel else 1)
    if vessel:
        assert [row["vessel_code"] for row in by_vessel] == [vessel]

    by_center = _rows(etl_settings, "cost_by_cost_center", **params)
    expected_centers = set(costs.loc[in_period, "cost_center"])
    assert {row["cost_center"] for row in by_center} == expected_centers

    for rows in (by_category, by_vessel, by_center):
        assert sum(row["amount_usd"] for row in rows) == total
        assert abs(sum(row["share_pct"] for row in rows) - 100) <= Decimal("0.05")


def _mission_figures(missions: pd.DataFrame) -> dict:
    """The mission performance definition in pandas and Decimal, without SQL."""
    count = len(missions)
    if not count:
        return {"missions_completed": 0, "completed_on_time": 0, "on_time_pct": None}
    end = _ts(missions["actual_end"])
    planned = _ts(missions["planned_end"])
    on_time = int((end <= planned).sum())
    delay = sum(
        (Decimal(max(seconds, 0)) for seconds in (end - planned).dt.total_seconds().astype(int)),
        Decimal(0),
    )
    estimated = sum(_dec(missions["estimated_cost_usd"]), Decimal(0))
    actual = sum(_dec(missions["actual_cost_usd"]), Decimal(0))
    return {
        "missions_completed": count,
        "completed_on_time": on_time,
        "on_time_pct": _round(Decimal(100) * on_time / count, "0.1"),
        "avg_delay_hours": _round(delay / count / 3600, "0.1"),
        "estimated_cost_usd": estimated,
        "actual_cost_usd": actual,
        "cost_variance_pct": _round(Decimal(100) * (actual - estimated) / estimated, "0.01"),
    }


@pytest.mark.parametrize(("start", "end", "vessel"), SCENARIOS)
def test_mission_performance_and_by_type(etl_settings, frames, start, end, vessel) -> None:
    missions = frames["missions"]
    ended = _ts(missions["actual_end"])
    scope = missions[
        (missions["status"] == "completed")
        & (ended >= pd.Timestamp(_utc(start)))
        & (ended < pd.Timestamp(_utc(end)))
        & missions["vessel_code"].isin(_vessel_codes(frames, vessel))
    ]
    params = {"period_start": start, "period_end": end, "vessel_code": vessel}
    row = run_kpi(etl_settings, "mission_performance", **params)
    expected = _mission_figures(scope)
    assert {key: row[key] for key in expected} == expected
    if vessel is None and start.year == 2025:
        assert row["missions_completed"] > 300  # a year of the simulated fleet

    by_type = _rows(etl_settings, "missions_by_type", **params)
    assert len(by_type) == 6  # every mission type, also those without completed missions
    for type_row in by_type:
        rows = scope[scope["mission_type_code"] == type_row["mission_type"]]
        figures = _mission_figures(rows)
        assert {key: type_row[key] for key in figures} == figures, type_row["mission_type"]
    assert sum(r["missions_completed"] for r in by_type) == row["missions_completed"]
    assert sum(r["completed_on_time"] for r in by_type) == row["completed_on_time"]


RECORDABLE = {"medical_treatment", "lost_time_injury"}


def _hse_scope(frames, start, end, vessel):
    codes = _vessel_codes(frames, vessel)
    hours = frames["hse_worked_hours"]
    month = pd.to_datetime(hours["month"]).dt.date
    hours = hours[(month >= start) & (month < end) & hours["vessel_code"].isin(codes)]
    events = frames["hse_events"]
    when = _ts(events["occurred_at"])
    events = events[
        (when >= pd.Timestamp(_utc(start)))
        & (when < pd.Timestamp(_utc(end)))
        & events["vessel_code"].isin(codes)
    ]
    return hours, events


def _rate(count: int, hours: Decimal) -> Decimal | None:
    return _round(Decimal(200_000) * count / hours, "0.01") if hours else None


@pytest.mark.parametrize(("start", "end", "vessel"), SCENARIOS)
def test_hse_rates_monthly_and_by_vessel(etl_settings, frames, start, end, vessel) -> None:
    hours, events = _hse_scope(frames, start, end, vessel)
    worked = sum(_dec(hours["worked_hours"]), Decimal(0))
    types = events["event_type"]
    recordable = int(types.isin(RECORDABLE).sum())
    params = {"period_start": start, "period_end": end, "vessel_code": vessel}
    row = run_kpi(etl_settings, "hse_rates", **params)
    assert row["worked_hours"] == worked
    assert row["events"] == len(events)
    assert row["recordable_injuries"] == recordable
    assert row["lost_time_injuries"] == int((types == "lost_time_injury").sum())
    assert row["lost_days"] == sum(int(v) for v in events["lost_days"] if v != "")
    assert row["trir"] == _rate(recordable, worked)
    assert row["ltir"] == _rate(int((types == "lost_time_injury").sum()), worked)
    assert row["near_miss_rate"] == _rate(int((types == "near_miss").sum()), worked)
    if vessel is None and start.year == 2025:
        assert row["lost_time_injuries"] > 0 and row["events"] > 500  # a year of the fleet

    months = _rows(etl_settings, "hse_monthly", **params)
    assert len(months) == (end.year - start.year) * 12 + end.month - start.month
    assert sum(m["events"] for m in months) == row["events"]
    assert sum((m["worked_hours"] for m in months), Decimal(0)) == worked
    assert sum(m["recordable_injuries"] for m in months) == recordable

    if vessel is None:
        by_vessel = _rows(etl_settings, "hse_by_vessel", period_start=start, period_end=end)
        assert sum(r["events"] for r in by_vessel) == row["events"]
        assert sum((r["worked_hours"] for r in by_vessel), Decimal(0)) == worked
        for r in by_vessel:
            assert r["trir"] == _rate(r["recordable_injuries"], r["worked_hours"]), r


def test_every_reference_query_is_tested() -> None:
    names = {path.stem for path in Path(KPI_SQL).glob("*.sql")}
    tested = {
        "fleet_utilization", "total_operating_cost", "budget_variance", "fuel_consumption",
        "co2_emissions", "mtbf", "mttr", "maintenance_compliance", "overdue_orders",
        "reliability_by_equipment", "fuel_by_day", "fuel_by_mode", "cost_by_category",
        "cost_by_vessel", "cost_by_cost_center", "mission_performance", "missions_by_type",
        "hse_rates", "hse_monthly", "hse_by_vessel",
    }  # fmt: skip
    assert names == tested
