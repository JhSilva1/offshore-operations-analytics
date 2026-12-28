"""Simulated HSE data: worked hours follow each vessel's daily plan, events agree with the
rest of the data, and the planted hotspot vessel stands out."""

from collections import defaultdict
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from ooad_pipelines.generate import random_streams
from ooad_pipelines.generators import catalog
from ooad_pipelines.generators.hse import build_hse
from ooad_pipelines.generators.simulation import build_world
from ooad_pipelines.settings import REPO_ROOT


@pytest.fixture(scope="module")
def world(config):
    streams = random_streams(config.seed)
    built = build_world(config, streams)
    return built


def test_one_row_per_vessel_and_month(tables, config) -> None:
    rows = tables["hse_worked_hours"]
    assert len(rows) == len(tables["vessels"]) * config.months
    assert len({(r["vessel_code"], r["month"]) for r in rows}) == len(rows)
    for row in rows:
        assert row["month"].day == 1
        hours = Decimal(str(row["worked_hours"]))
        assert hours == Decimal(row["person_days"]) * Decimal(str(catalog.HSE_HOURS_PER_PERSON_DAY))


def test_nobody_works_on_a_laid_up_vessel(world, config) -> None:
    streams = random_streams(config.seed)
    hours, events, _ = build_hse(world, streams["hse"])
    laid_up = {v.code: v.laid_up_from for v in world.vessels if v.laid_up_from is not None}
    assert laid_up
    for code, first_day in laid_up.items():
        start = world.day_start(first_day)
        assert not [e for e in events if e["vessel_code"] == code and e["occurred_at"] >= start]
        full_months = [r for r in hours if r["vessel_code"] == code and r["month"] > start.date()]
        assert all(r["person_days"] == 0 for r in full_months)


def test_events_agree_with_the_other_tables(tables, config) -> None:
    events = tables["hse_events"]
    assert len(events) > 500
    missions = {m["code"]: m for m in tables["missions"]}
    equipment = {e["code"]: e for e in tables["equipment"]}
    start = datetime.combine(config.start, datetime.min.time(), tzinfo=UTC)
    for event in events:
        assert start <= event["occurred_at"] < config.as_of
        if event["mission_code"]:
            mission = missions[event["mission_code"]]
            assert mission["vessel_code"] == event["vessel_code"]
            assert mission["status"] != "cancelled"
            assert mission["planned_start"] - timedelta(days=1) <= event["occurred_at"]
        if event["equipment_code"]:
            assert equipment[event["equipment_code"]]["vessel_code"] == event["vessel_code"]


def test_event_fields_follow_the_database_rules(tables, config) -> None:
    events = tables["hse_events"]
    codes = [e["code"] for e in events]
    assert codes == [f"SIM-HSE-{n:05d}" for n in range(1, len(events) + 1)]
    assert [e["occurred_at"] for e in events] == sorted(e["occurred_at"] for e in events)
    for event in events:
        assert event["event_type"] in catalog.HSE_RATES_PER_200K
        lti = event["event_type"] == "lost_time_injury"
        assert (event["lost_days"] is not None and event["lost_days"] > 0) == lti
        if event["status"] == "closed":
            assert event["occurred_at"] <= event["closed_at"] <= config.as_of
        else:
            assert event["status"] == "open" and event["closed_at"] is None
        if event["event_type"] in ("first_aid", "observation"):
            assert event["severity"] == "low"


def test_rates_are_near_the_simulated_assumptions(tables, facts) -> None:
    hours = sum(Decimal(str(r["worked_hours"])) for r in tables["hse_worked_hours"])
    hotspot = facts["hse"]["hotspot_vessel"]
    per_vessel_hours: dict[str, Decimal] = defaultdict(Decimal)
    for row in tables["hse_worked_hours"]:
        per_vessel_hours[row["vessel_code"]] += Decimal(str(row["worked_hours"]))
    counts: dict[str, int] = defaultdict(int)
    by_vessel: dict[str, int] = defaultdict(int)
    for event in tables["hse_events"]:
        counts[event["event_type"]] += 1
        by_vessel[event["vessel_code"]] += 1
    observed = float(counts["observation"]) / float(hours) * 200_000
    # Vessels differ (and one is a hotspot), so the fleet rate is only near the base rate.
    assert (
        0.8 * catalog.HSE_RATES_PER_200K["observation"]
        < observed
        < 1.6 * catalog.HSE_RATES_PER_200K["observation"]
    )
    rate = {code: by_vessel[code] / float(per_vessel_hours[code]) for code in per_vessel_hours}
    assert max(rate, key=rate.get) == hotspot
    assert facts["hse"]["events_by_type"] == dict(sorted(counts.items()))


def test_event_types_match_migration_0009() -> None:
    migration = REPO_ROOT / "backend" / "migrations" / "versions"
    text = next(migration.glob("0009_*.py")).read_text(encoding="utf-8")
    allowed = "', '".join(catalog.HSE_RATES_PER_200K)
    assert f"event_type IN ('{allowed}')" in text.replace('"\n            "', "").replace('" "', "")
