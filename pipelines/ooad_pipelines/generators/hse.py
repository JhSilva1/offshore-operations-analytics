"""Simulated health, safety and environment (HSE) data: worked hours and events.

Built from the daily plan of each vessel, so the data agrees with the rest: nobody works on a
laid-up vessel, few people are on board in dry dock, and an event during a mission names it.
Uses its own random stream ("hse"): adding it changed no other generated file.
Every parameter is in catalog.py and docs/simulation-assumptions.md; none is an industry value.
"""

from collections import defaultdict
from datetime import date, timedelta

import numpy as np

from ooad_pipelines.generators import catalog
from ooad_pipelines.generators.simulation import World

SEVERITIES = ("low", "medium", "high")


def _month(day: date) -> date:
    return day.replace(day=1)


def worked_hours(world: World, rng: np.random.Generator) -> tuple[list[dict], dict]:
    """One row per vessel and month, and the people on board per vessel and day."""
    rows: list[dict] = []
    people: dict[str, list[int]] = {}
    for vessel in world.vessels:
        daily = []
        for plan in world.plan[vessel.code]:
            low, high = catalog.HSE_CREW_ON_BOARD[plan.state]
            daily.append(int(round(vessel.crew_capacity * rng.uniform(low, high))))
        people[vessel.code] = daily
        by_month: dict[date, int] = defaultdict(int)
        for day, count in enumerate(daily):
            by_month[_month(world.day_to_date(day))] += count
        for month in sorted(by_month):
            rows.append(
                {
                    "vessel_code": vessel.code,
                    "month": month,
                    "person_days": by_month[month],
                    "worked_hours": round(by_month[month] * catalog.HSE_HOURS_PER_PERSON_DAY, 1),
                }
            )
    return rows, people


def build_hse(world: World, rng: np.random.Generator) -> tuple[list[dict], list[dict], dict]:
    """Worked hours, events (sorted by time, codes SIM-HSE-00001...) and the planted facts."""
    hours_rows, people = worked_hours(world, rng)
    vessels = world.vessels
    hotspot = vessels[int(rng.integers(len(vessels)))].code
    factor = {
        v.code: catalog.HSE_HOTSPOT_FACTOR
        if v.code == hotspot
        else float(np.clip(rng.lognormal(0.0, 0.2), 0.6, 1.6))
        for v in vessels
    }
    equipment = defaultdict(list)
    for item in world.equipment:
        equipment[item.vessel_code].append(item.code)
    as_of = world.config.as_of

    drafts = []
    for vessel in vessels:
        daily = people[vessel.code]
        for event_type, rate in catalog.HSE_RATES_PER_200K.items():
            # Poisson per day: the expected count follows the hours worked that day.
            expected = np.array(daily) * catalog.HSE_HOURS_PER_PERSON_DAY / 200_000 * rate
            counts = rng.poisson(expected * factor[vessel.code])
            for day in np.flatnonzero(counts):
                for _ in range(int(counts[day])):
                    drafts.append((vessel.code, int(day), event_type))

    events = []
    for vessel_code, day, event_type in drafts:
        plan = world.plan[vessel_code][day]
        occurred = world.day_start(day, float(rng.uniform(0, 24)))
        occurred = occurred.replace(microsecond=0, second=0)
        severity = SEVERITIES[int(rng.choice(3, p=catalog.HSE_SEVERITY[event_type]))]
        titles = catalog.HSE_TITLES[event_type]
        title = titles[int(rng.integers(len(titles)))]
        with_equipment = event_type in ("property_damage", "environmental") or (
            event_type == "near_miss" and rng.random() < 0.3
        )
        equipment_code = None
        if with_equipment and equipment[vessel_code]:
            options = equipment[vessel_code]
            equipment_code = options[int(rng.integers(len(options)))]
        low, high = catalog.HSE_DAYS_TO_CLOSE[severity]
        closed = occurred + timedelta(days=float(rng.uniform(low, high)))
        closed = closed.replace(microsecond=0, second=0)
        lost_days = None
        if event_type == "lost_time_injury":
            lost_days = int(min(1 + rng.geometric(0.12), 90))
        events.append(
            {
                "vessel_code": vessel_code,
                "mission_code": plan.mission_code if plan.state == "mission" else None,
                "equipment_code": equipment_code,
                "occurred_at": occurred,
                "event_type": event_type,
                "severity": severity,
                "title": title,
                "description": (
                    f"{title}. Reported on board {vessel_code} (simulated record). "
                    "Investigation and actions follow the vessel's procedure."
                ),
                "lost_days": lost_days,
                "status": "closed" if closed <= as_of else "open",
                "closed_at": closed if closed <= as_of else None,
            }
        )
    events.sort(key=lambda e: (e["occurred_at"], e["vessel_code"], e["event_type"]))
    for number, event in enumerate(events, start=1):
        event["code"] = f"SIM-HSE-{number:05d}"

    by_type = defaultdict(int)
    for event in events:
        by_type[event["event_type"]] += 1
    facts = {"hotspot_vessel": hotspot, "events_by_type": dict(sorted(by_type.items()))}
    return hours_rows, events, facts
