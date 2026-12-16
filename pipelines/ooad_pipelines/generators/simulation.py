"""Builds the simulated world: fleet, equipment, missions and what each vessel does each day.

The daily plan is the backbone of coherence. Fuel, equipment hours, sensor readings,
maintenance windows and costs are all derived from it, so they cannot contradict each other
(for example, a vessel in dry dock has no fuel records and no missions).
"""

from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta

import numpy as np

from ooad_pipelines.generators import catalog
from ooad_pipelines.generators.config import GeneratorConfig


@dataclass
class Vessel:
    code: str
    name: str
    vessel_type: str
    home_port: str
    deadweight_t: float
    fuel_capacity_m3: float
    crew_capacity: int
    deck_area_m2: float | None
    build_year: int
    efficiency: float  # fuel multiplier: 1.05 burns 5% more than a typical vessel of its type
    dry_dock: tuple[int, int] | None = None  # day indexes [start, end)
    laid_up_from: int | None = None  # day index from which the vessel is out of service
    status: str = "standby"


@dataclass
class Equipment:
    code: str
    vessel_code: str
    equipment_type: str
    name: str
    manufacturer: str
    installed_on: date
    criticality: str
    initial_hours: float
    hours_since_service: float
    run_hours: list[float] = field(default_factory=list)  # one value per day of the period
    status: str = "operational"
    last_maintenance_at: datetime | None = None
    next_maintenance_due_at: datetime | None = None


@dataclass
class Mission:
    code: str
    vessel_code: str
    mission_type: str
    start_day: int  # day index; may be >= period length for planned future missions
    days: int
    status: str = "planned"
    actual_start: datetime | None = None
    actual_end: datetime | None = None
    estimated_cost_usd: float = 0.0
    actual_cost_usd: float | None = None
    origin: str = ""
    destination: str = ""


@dataclass
class DayPlan:
    """What one vessel does on one day. modes: list of (operating_mode, hours)."""

    state: str  # mission | port | dry_dock | inactive
    modes: list[tuple[str, float]]
    mission_code: str | None = None


@dataclass
class World:
    config: GeneratorConfig
    vessels: list[Vessel]
    equipment: list[Equipment]
    missions: list[Mission]
    plan: dict[str, list[DayPlan]]  # vessel code -> one DayPlan per day
    truth: dict[str, object] = field(default_factory=dict)  # facts planted for later checks

    def day_to_date(self, day: int) -> date:
        return self.config.start + timedelta(days=day)

    def day_start(self, day: int, hour: float = 0.0) -> datetime:
        base = datetime.combine(self.day_to_date(day), datetime.min.time(), tzinfo=UTC)
        return base + timedelta(hours=hour)


# ---------------------------------------------------------------------------------- fleet


def build_fleet(config: GeneratorConfig, rng: np.random.Generator) -> list[Vessel]:
    names = [f"{p} {b}" for p in catalog.NAME_PREFIXES for b in catalog.NAME_BIRDS]
    total = sum(config.fleet_mix.values())
    chosen = rng.choice(len(names), size=total, replace=False)
    vessels: list[Vessel] = []
    index = 0
    for vessel_type, count in config.fleet_mix.items():
        dwt, fuel_cap, crew, deck = catalog.VESSEL_SPECS[vessel_type]
        for number in range(1, count + 1):
            vessels.append(
                Vessel(
                    code=f"SIM-{vessel_type}-{number:02d}",
                    name=names[int(chosen[index])],
                    vessel_type=vessel_type,
                    home_port=catalog.HOME_PORTS[int(rng.integers(len(catalog.HOME_PORTS)))],
                    deadweight_t=round(float(rng.uniform(*dwt)), -1),
                    fuel_capacity_m3=round(float(rng.uniform(*fuel_cap)), -1),
                    crew_capacity=int(rng.integers(crew[0], crew[1] + 1)),
                    deck_area_m2=round(float(rng.uniform(*deck)), -1) if deck else None,
                    build_year=int(rng.integers(2006, 2021)),
                    efficiency=float(np.clip(rng.normal(1.0, 0.06), 0.88, 1.15)),
                )
            )
            index += 1

    days = config.days
    candidates = [v for v in vessels if v.vessel_type != "CREW"]
    order = rng.permutation(len(candidates))
    for i in order[: config.dry_dock_vessels]:
        start = int(rng.integers(20, days - 60))
        candidates[int(i)].dry_dock = (start, start + int(rng.integers(14, 29)))
    laid_up_pool = [v for v in vessels if v.vessel_type == "PSV" and v.dry_dock is None]
    for i in rng.permutation(len(laid_up_pool))[: config.laid_up_vessels]:
        laid_up_pool[int(i)].laid_up_from = days - int(rng.integers(45, 76))
    return vessels


def build_equipment(
    config: GeneratorConfig, vessels: list[Vessel], rng: np.random.Generator
) -> list[Equipment]:
    items: list[Equipment] = []
    for vessel in vessels:
        fitted = catalog.STANDARD_EQUIPMENT + catalog.EXTRA_EQUIPMENT[vessel.vessel_type]
        for suffix, equipment_type, criticality in fitted:
            interval = catalog.EQUIPMENT_RANGES[equipment_type][5]
            build_date = date(vessel.build_year, int(rng.integers(1, 13)), 1)
            # 20% of items were replaced after the vessel was built.
            if rng.random() < 0.2:
                span = (config.start - build_date).days
                installed_on = build_date + timedelta(days=int(rng.integers(30, span)))
            else:
                installed_on = build_date
            years = (config.start - installed_on).days / 365.25
            annual_hours = {"MAIN_ENGINE": 3600, "GENERATOR": 6500}.get(equipment_type, 2000)
            items.append(
                Equipment(
                    code=f"{vessel.code}-{suffix}",
                    vessel_code=vessel.code,
                    equipment_type=equipment_type,
                    name=f"{catalog.EQUIPMENT_NAMES[equipment_type]} {suffix[-1]}",
                    manufacturer=catalog.MANUFACTURERS[
                        int(rng.integers(len(catalog.MANUFACTURERS)))
                    ],
                    installed_on=installed_on,
                    criticality=criticality,
                    initial_hours=round(years * annual_hours * float(rng.uniform(0.6, 1.0)), 1),
                    # Start part-way through the service interval, so services are spread out.
                    hours_since_service=float(rng.uniform(0, interval * 0.9)),
                )
            )
    return items


# ------------------------------------------------------------------------- missions & plan


def _blocked(vessel: Vessel, start: int, length: int) -> int | None:
    """If [start, start+length) hits dry dock, return the first free day after it."""
    if vessel.dry_dock:
        dd_start, dd_end = vessel.dry_dock
        if start < dd_end and start + length > dd_start:
            return dd_end
    return None


def build_missions(
    config: GeneratorConfig, vessels: list[Vessel], rng: np.random.Generator
) -> list[Mission]:
    missions: list[Mission] = []
    days = config.days
    for vessel in vessels:
        weights = catalog.MISSIONS_BY_VESSEL_TYPE[vessel.vessel_type]
        types = list(weights)
        probabilities = np.array(list(weights.values()))
        probabilities = probabilities / probabilities.sum()
        cursor = int(rng.integers(0, 7))
        future_planned = 0
        while future_planned < 1:
            mission_type = types[int(rng.choice(len(types), p=probabilities))]
            (low, high), _ = catalog.MISSION_PROFILE[mission_type]
            length = int(rng.integers(low, high + 1))
            free_day = _blocked(vessel, cursor, length)
            if free_day is not None:
                cursor = free_day + int(rng.integers(*catalog.PORT_GAP_DAYS))
                continue
            if vessel.laid_up_from is not None and cursor + length > vessel.laid_up_from:
                break
            if cursor >= days:
                future_planned += 1
            missions.append(
                Mission(
                    code="",  # numbered after sorting by date
                    vessel_code=vessel.code,
                    mission_type=mission_type,
                    start_day=cursor,
                    days=length,
                    origin=vessel.home_port,
                    destination=catalog.OFFSHORE_UNITS[
                        int(rng.integers(len(catalog.OFFSHORE_UNITS)))
                    ],
                )
            )
            cursor += length + int(rng.integers(*catalog.PORT_GAP_DAYS))

    missions.sort(key=lambda m: (m.start_day, m.vessel_code))
    for number, mission in enumerate(missions, start=1):
        mission.code = f"SIM-MS-{number:04d}"
    return missions


def settle_missions(world: World, rng: np.random.Generator) -> None:
    """Statuses, actual dates and costs as seen at the export moment (config.as_of)."""
    days = world.config.days
    for mission in world.missions:
        rate = catalog.MISSION_DIRECT_COST_PER_DAY_USD[mission.mission_type]
        mission.estimated_cost_usd = round(rate * mission.days * float(rng.uniform(0.95, 1.05)), -2)
        planned_start = world.day_start(mission.start_day, 6)
        planned_end = world.day_start(mission.start_day + mission.days, 6)
        if mission.start_day >= days:
            mission.status = "planned"
        elif mission.start_day + mission.days <= days:
            if rng.random() < 0.03:
                mission.status = "cancelled"
                # Mobilisation already spent before the cancellation.
                mission.actual_cost_usd = round(
                    mission.estimated_cost_usd * float(rng.uniform(0.02, 0.08)), 2
                )
            else:
                mission.status = "completed"
                mission.actual_start = planned_start + timedelta(hours=float(rng.uniform(0, 8)))
                mission.actual_end = planned_end + timedelta(hours=float(rng.uniform(-6, 20)))
                overrun = float(np.clip(rng.normal(1.04, 0.08), 0.85, 1.40))
                mission.actual_cost_usd = round(mission.estimated_cost_usd * overrun, 2)
                if mission.actual_end > world.config.as_of:  # still at sea at export time
                    mission.status = "in_progress"
                    mission.actual_end = None
                    mission.actual_cost_usd = None
        else:
            mission.status = "in_progress"
            mission.actual_start = planned_start + timedelta(hours=float(rng.uniform(0, 8)))


def _mission_day_modes(
    mission: Mission, day_index: int, rng: np.random.Generator
) -> list[tuple[str, float]]:
    _, on_location_mode = catalog.MISSION_PROFILE[mission.mission_type]
    if mission.days == 1:
        transit = round(float(rng.uniform(5, 9)), 1)
        standby = round(float(rng.uniform(2, 5)), 1)
        return [
            ("transit", transit),
            ("standby", standby),
            ("port", round(24 - transit - standby, 1)),
        ]
    if day_index in (0, mission.days - 1):
        transit = round(float(rng.uniform(6, 10)), 1)
        modes = [("transit", transit), (on_location_mode, round(24 - transit, 1))]
    else:
        modes = [(on_location_mode, 24.0)]
    merged: dict[str, float] = {}
    for mode, hours in modes:
        merged[mode] = round(merged.get(mode, 0.0) + hours, 1)
    return list(merged.items())


def build_plan(world: World, rng: np.random.Generator) -> None:
    days = world.config.days
    active = {m.vessel_code: [] for m in world.missions}
    for mission in world.missions:
        if mission.status != "cancelled" and mission.start_day < days:
            active[mission.vessel_code].append(mission)

    for vessel in world.vessels:
        plan = [DayPlan("port", [("port", 24.0)]) for _ in range(days)]
        for mission in active.get(vessel.code, []):
            for offset in range(mission.days):
                day = mission.start_day + offset
                if day < days:
                    modes = _mission_day_modes(mission, offset, rng)
                    plan[day] = DayPlan("mission", modes, mission.code)
        if vessel.dry_dock:
            for day in range(*vessel.dry_dock):
                plan[day] = DayPlan("dry_dock", [])
        if vessel.laid_up_from is not None:
            for day in range(vessel.laid_up_from, days):
                plan[day] = DayPlan("inactive", [])
        world.plan[vessel.code] = plan


def build_world(config: GeneratorConfig, streams: dict[str, np.random.Generator]) -> World:
    vessels = build_fleet(config, streams["fleet"])
    equipment = build_equipment(config, vessels, streams["fleet"])
    missions = build_missions(config, vessels, streams["missions"])
    world = World(config=config, vessels=vessels, equipment=equipment, missions=missions, plan={})
    settle_missions(world, streams["missions"])
    build_plan(world, streams["missions"])
    status_by_state = {
        "mission": "operating",
        "port": "standby",
        "dry_dock": "dry_dock",
        "inactive": "inactive",
    }
    for vessel in vessels:
        vessel.status = status_by_state[world.plan[vessel.code][-1].state]
    world.truth["dry_dock"] = {
        v.code: [str(world.day_to_date(d)) for d in v.dry_dock] for v in vessels if v.dry_dock
    }
    world.truth["laid_up"] = {
        v.code: str(world.day_to_date(v.laid_up_from))
        for v in vessels
        if v.laid_up_from is not None
    }
    return world
