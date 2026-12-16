"""Equipment run hours, sensor readings and maintenance orders.

Order of work, so the three stay consistent:
1. daily run hours come from what the vessel does that day (the plan);
2. failure and early-warning events are placed on days the equipment runs;
3. repair days stop the equipment (run hours set to 0);
4. preventive orders open when run hours since the last service pass the interval;
5. readings are taken on days the equipment runs, drifting before each event.
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta

import numpy as np

from ooad_pipelines.generators import catalog
from ooad_pipelines.generators.simulation import DayPlan, Equipment, World

AT_SEA_MODES = ("transit", "dp_operation", "standby")
FAILURE_WEIGHTS = {
    "MAIN_ENGINE": 3.0,
    "GENERATOR": 3.0,
    "PUMP": 1.0,
    "COMPRESSOR": 1.5,
    "HYDRAULIC": 2.0,
    "AUX": 1.5,
}
MIN_DAYS_BETWEEN_EVENTS = 20


@dataclass
class HealthEvent:
    """A degradation that ends in a failure (corrective) or is caught early (predictive)."""

    kind: str  # CORRECTIVE | PREDICTIVE
    equipment_code: str
    window_start: int  # first day of drift in the readings
    event_day: int  # failure day, or the day the drift is detected
    event_hour: float
    downtime_hours: float
    failure_mode: str | None = None


@dataclass
class Order:
    equipment_code: str
    maintenance_type: str
    priority: str
    title: str
    opened_at: datetime
    due_date: date | None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    downtime_hours: float | None = None
    labor_cost: float = 0.0
    parts_cost: float = 0.0
    failure_mode: str | None = None
    status: str = "open"
    description: str = ""
    code: str = ""


def _daily_run_hours(item: Equipment, day: DayPlan, rng: np.random.Generator) -> float:
    if day.state in ("dry_dock", "inactive"):
        return 0.0
    hours = dict(day.modes)
    at_sea = sum(hours.get(mode, 0.0) for mode in AT_SEA_MODES)
    dp = hours.get("dp_operation", 0.0)
    suffix = item.code.rsplit("-", 1)[1]
    match item.equipment_type:
        case "MAIN_ENGINE":
            share = (0.85, 1.0) if suffix == "ME1" else (0.55, 0.9)
            value = at_sea * rng.uniform(*share)
        case "GENERATOR":
            if day.state == "mission":
                share = (0.5, 0.7) if suffix == "GE1" else (0.3, 0.5)
            else:
                share = (0.4, 0.6) if suffix == "GE1" else (0.0, 0.3)
            value = 24 * rng.uniform(*share)
        case "PUMP":
            value = rng.uniform(1, 3)
        case "COMPRESSOR":
            value = rng.uniform(2, 5)
        case "HYDRAULIC":
            value = dp * rng.uniform(0.5, 0.8)
        case _:  # AUX: towing winch, used on location and a little in transit
            value = (dp * rng.uniform(0.3, 0.6) + at_sea * 0.05) if day.state == "mission" else 0
    return round(min(float(value), 24.0), 1)


def _place_events(
    world: World, run: dict[str, np.ndarray], rng: np.random.Generator
) -> list[HealthEvent]:
    days = world.config.days
    items = world.equipment
    weights = np.array([FAILURE_WEIGHTS[i.equipment_type] for i in items])
    weights = weights / weights.sum()
    taken: dict[str, list[int]] = {}
    events: list[HealthEvent] = []
    # A few events on the last days, so the export catches work in progress.
    at_end = {"CORRECTIVE": [days - 1, days - 2], "PREDICTIVE": [days - 1, days - 3]}
    plan = [("CORRECTIVE", world.config.corrective_failures), ("PREDICTIVE", 25)]
    for kind, count in plan:
        fixed_days = list(at_end[kind])
        placed = attempts = 0
        while placed < count and attempts < count * 200:
            attempts += 1
            item = items[int(rng.choice(len(items), p=weights))]
            day = fixed_days[0] if fixed_days else int(rng.integers(15, days))
            if run[item.code][day] <= 0:
                continue
            if any(
                abs(day - other) < MIN_DAYS_BETWEEN_EVENTS for other in taken.get(item.code, [])
            ):
                continue
            taken.setdefault(item.code, []).append(day)
            if fixed_days:
                fixed_days.pop(0)
            window = int(rng.integers(4, 11)) if kind == "CORRECTIVE" else int(rng.integers(6, 13))
            if kind == "CORRECTIVE":
                downtime = float(rng.uniform(8, 72))
                mode_list = catalog.FAILURE_MODES[item.equipment_type]
                failure_mode = mode_list[int(rng.integers(len(mode_list)))]
            else:
                downtime = float(rng.uniform(4, 16))
                failure_mode = None
            events.append(
                HealthEvent(
                    kind=kind,
                    equipment_code=item.code,
                    window_start=max(0, day - window),
                    event_day=day,
                    event_hour=round(float(rng.uniform(1, 22)), 2),
                    downtime_hours=round(downtime, 1),
                    failure_mode=failure_mode,
                )
            )
            placed += 1
    return events


def _priority(criticality: str, kind: str) -> str:
    if kind == "CORRECTIVE":
        return "critical" if criticality in ("critical", "high") else "high"
    if kind == "PREDICTIVE":
        return "high" if criticality == "critical" else "medium"
    return {"critical": "high", "high": "medium"}.get(criticality, "low")


def _labor_cost(hours: float, rng: np.random.Generator) -> float:
    technicians = int(rng.integers(1, 4))
    return round(technicians * hours * catalog.MAINTENANCE_LABOR_RATE_USD, 2)


def _parts_cost(item: Equipment, kind: str, rng: np.random.Generator) -> float:
    scale = {"MAIN_ENGINE": 3.0, "GENERATOR": 2.0, "HYDRAULIC": 1.5}.get(item.equipment_type, 1.0)
    low, high = {
        "PREVENTIVE": (800, 6_000),
        "CORRECTIVE": (5_000, 40_000),
        "PREDICTIVE": (2_000, 15_000),
        "INSPECTION": (0, 0),
    }[kind]
    return round(float(rng.uniform(low, high)) * scale, 2) if high else 0.0


def _settle(order: Order, start: datetime, work_hours: float, as_of: datetime) -> None:
    """Fill dates and status as seen at the export moment."""
    if start >= as_of:
        order.status = "scheduled"
        return
    order.started_at = start
    end = start + timedelta(hours=work_hours)
    if end > as_of:
        order.status = "in_progress"
        return
    order.completed_at = end
    order.downtime_hours = round(work_hours, 2)
    order.status = "completed"


def simulate_equipment(world: World, rng: np.random.Generator) -> list[Order]:
    config = world.config
    as_of = config.as_of
    by_code = {item.code: item for item in world.equipment}

    run = {
        item.code: np.array(
            [_daily_run_hours(item, day, rng) for day in world.plan[item.vessel_code]]
        )
        for item in world.equipment
    }

    events = _place_events(world, run, rng)
    orders: list[Order] = []
    for event in events:
        item = by_code[event.equipment_code]
        opened = world.day_start(event.event_day, event.event_hour)
        # A failure is worked on at once; an early warning is planned for the next days.
        delay = rng.uniform(0.5, 4) if event.kind == "CORRECTIVE" else rng.uniform(12, 72)
        start = opened + timedelta(hours=float(delay))
        _stop_equipment(world, run[item.code], start, event.downtime_hours)
        if event.kind == "CORRECTIVE":
            title = f"Corrective repair - {item.name}: {event.failure_mode}"
            due = opened.date() + timedelta(days=2)
        else:
            title = f"Predictive maintenance - {item.name}: abnormal vibration trend"
            due = opened.date() + timedelta(days=5)
        order = Order(
            equipment_code=item.code,
            maintenance_type=event.kind,
            priority=_priority(item.criticality, event.kind),
            title=title,
            opened_at=opened,
            due_date=due,
            failure_mode=event.failure_mode,
            description="Simulated order opened from the equipment health simulation.",
        )
        _settle(order, start, event.downtime_hours, as_of)
        if order.status == "completed":
            order.labor_cost = _labor_cost(event.downtime_hours, rng)
            order.parts_cost = _parts_cost(item, event.kind, rng)
        orders.append(order)

    orders.extend(_preventive_orders(world, run, rng))
    orders.extend(_inspection_orders(world, rng))

    orders.sort(key=lambda o: (o.opened_at, o.equipment_code))
    for number, order in enumerate(orders, start=1):
        order.code = f"SIM-MO-{number:05d}"

    _update_equipment(world, run, orders, events, rng)
    world.truth["health_events"] = events
    world.truth["run_hours"] = run
    return orders


def _stop_equipment(world: World, hours: np.ndarray, start: datetime, downtime: float) -> None:
    """No running while under repair: cut the start day, zero the following days."""
    first = (start.date() - world.config.start).days
    if first >= len(hours):
        return
    start_hour = start.hour + start.minute / 60
    hours[first] = round(min(hours[first], start_hour), 1)
    last = (start + timedelta(hours=downtime)).date()
    for day in range(first + 1, min(len(hours), (last - world.config.start).days + 1)):
        hours[day] = 0.0


def _preventive_orders(
    world: World, run: dict[str, np.ndarray], rng: np.random.Generator
) -> list[Order]:
    days = world.config.days
    as_of = world.config.as_of
    orders: list[Order] = []
    for item in world.equipment:
        interval = catalog.EQUIPMENT_RANGES[item.equipment_type][5]
        plan = world.plan[item.vessel_code]
        since = item.hours_since_service
        pending_until = -1  # day index up to which an order is already open
        for day in range(days):
            since += run[item.code][day]
            if since < interval or day <= pending_until:
                continue
            opened = world.day_start(day, 8)
            order = Order(
                equipment_code=item.code,
                maintenance_type="PREVENTIVE",
                priority=_priority(item.criticality, "PREVENTIVE"),
                title=f"Preventive service at {interval} h - {item.name}",
                opened_at=opened,
                due_date=opened.date() + timedelta(days=14),
                description="Simulated order opened when run hours passed the service interval.",
            )
            # Done on the first day alongside or in dry dock, a few days after opening.
            execution = None
            for candidate in range(day + int(rng.integers(0, 5)), days):
                if plan[candidate].state in ("port", "dry_dock"):
                    execution = candidate
                    break
            # Some recent orders are left waiting, so the data has overdue work to report.
            if execution is not None and day >= days - 50 and rng.random() < 0.25:
                execution = None
            if execution is None:
                order.status = "open"
                orders.append(order)
                break  # no more orders for this item until this one is done
            work_hours = float(rng.uniform(2, 10))
            start = world.day_start(execution, 7 + float(rng.uniform(0, 3)))
            start = max(start, opened + timedelta(hours=0.5))  # never before it was opened
            _settle(order, start, work_hours, as_of)
            if order.status == "completed":
                order.labor_cost = _labor_cost(work_hours, rng)
                order.parts_cost = _parts_cost(item, "PREVENTIVE", rng)
            orders.append(order)
            if order.status != "completed":
                break
            # The loop adds the days up to the service again; start counting after it.
            since = -float(run[item.code][day + 1 : execution + 1].sum())
            pending_until = execution
    return orders


def _inspection_orders(world: World, rng: np.random.Generator) -> list[Order]:
    days = world.config.days
    orders: list[Order] = []
    for item in world.equipment:
        if item.equipment_type not in ("MAIN_ENGINE", "GENERATOR"):
            continue
        plan = world.plan[item.vessel_code]
        port_days = [d for d in range(days) if plan[d].state == "port"]
        if not port_days:
            continue
        day = port_days[int(rng.integers(len(port_days)))]
        opened = world.day_start(day, 7)
        order = Order(
            equipment_code=item.code,
            maintenance_type="INSPECTION",
            priority="low",
            title=f"Annual condition inspection - {item.name}",
            opened_at=opened,
            due_date=opened.date() + timedelta(days=30),
            description="Simulated routine inspection.",
        )
        work_hours = float(rng.uniform(1, 3))
        _settle(order, opened + timedelta(hours=1), work_hours, world.config.as_of)
        if order.status == "completed":
            order.labor_cost = _labor_cost(work_hours, rng)
        orders.append(order)
    return orders


def _update_equipment(
    world: World,
    run: dict[str, np.ndarray],
    orders: list[Order],
    events: list[HealthEvent],
    rng: np.random.Generator,
) -> None:
    """Final state of each item at the export moment."""
    days = world.config.days
    as_of = world.config.as_of
    for item in world.equipment:
        hours = run[item.code]
        item.run_hours = hours.tolist()
        mine = [o for o in orders if o.equipment_code == item.code]
        done = [o.completed_at for o in mine if o.completed_at]
        item.last_maintenance_at = max(done) if done else None
        open_preventive = [
            o for o in mine if o.maintenance_type == "PREVENTIVE" and o.status != "completed"
        ]
        if open_preventive:
            due = open_preventive[0].due_date
            item.next_maintenance_due_at = datetime.combine(due, datetime.min.time(), as_of.tzinfo)
        else:
            interval = catalog.EQUIPMENT_RANGES[item.equipment_type][5]
            daily = max(float(hours[-60:].mean()), 0.5)
            remaining = max(interval - _hours_since_last_service(item, hours, mine, world), 0)
            item.next_maintenance_due_at = (as_of + timedelta(days=remaining / daily)).replace(
                hour=0, minute=0, second=0, microsecond=0
            )
        if any(o.maintenance_type == "CORRECTIVE" and o.status == "in_progress" for o in mine):
            item.status = "failed"
        elif any(o.status == "in_progress" for o in mine):
            item.status = "under_maintenance"
        elif any(
            o.maintenance_type == "PREDICTIVE" and o.status in ("open", "scheduled") for o in mine
        ) or any(
            e.equipment_code == item.code and e.window_start <= days - 1 < e.event_day
            for e in events
        ):
            item.status = "degraded"
        else:
            item.status = "operational"


def _hours_since_last_service(
    item: Equipment, hours: np.ndarray, orders: list[Order], world: World
) -> float:
    services = [
        o.completed_at for o in orders if o.maintenance_type == "PREVENTIVE" and o.completed_at
    ]
    if not services:
        return item.hours_since_service + float(hours.sum())
    last_day = (max(services).date() - world.config.start).days
    return float(hours[last_day + 1 :].sum())


# ------------------------------------------------------------------------------- readings


def build_readings(world: World, rng: np.random.Generator) -> list[dict]:
    """1-2 readings per day while the equipment runs, drifting before each health event."""
    events: list[HealthEvent] = world.truth["health_events"]
    by_item: dict[str, list[HealthEvent]] = {}
    for event in events:
        by_item.setdefault(event.equipment_code, []).append(event)

    rows: list[dict] = []
    for item in world.equipment:
        t_min, t_max, p_min, p_max, v_max, _ = catalog.EQUIPMENT_RANGES[item.equipment_type]
        t_span, p_span = t_max - t_min, p_max - p_min
        drift = np.zeros(world.config.days)
        for event in by_item.get(item.code, []):
            length = event.event_day - event.window_start + 1
            top = 1.0 if event.kind == "CORRECTIVE" else 0.7
            for offset in range(length):
                drift[event.window_start + offset] = top * (offset + 1) / length
        cumulative = item.initial_hours
        for day, run_hours in enumerate(item.run_hours):
            if run_hours <= 0:
                continue
            count = 1 if run_hours < 8 else 2
            slots = sorted(rng.choice(24, size=count, replace=False).tolist())
            for slot in slots:
                p = drift[day]
                temperature = rng.normal(t_min + 0.55 * t_span, 0.06 * t_span) + p * 0.35 * t_span
                pressure = rng.normal(p_min + 0.5 * p_span, 0.07 * p_span) - p * 0.25 * p_span
                vibration = max(0.1, rng.normal(0.35 * v_max, 0.06 * v_max)) + p * 0.8 * v_max
                spike = rng.random() < 0.005
                if spike:  # a single bad sample: sensor glitch or short transient
                    if rng.random() < 0.5:
                        vibration *= float(rng.uniform(2.5, 4))
                    else:
                        temperature += float(rng.uniform(0.5, 0.9)) * t_span
                minute = int(rng.integers(0, 60))
                rows.append(
                    {
                        "equipment_code": item.code,
                        "recorded_at": world.day_start(day, slot + minute / 60),
                        "temperature_c": round(float(temperature), 2),
                        "pressure_bar": round(max(float(pressure), 0.0), 2),
                        "vibration_mm_s": round(float(vibration), 2),
                        "operating_hours": round(cumulative + run_hours * (slot + 1) / 24, 1),
                        "injected_anomaly": bool(spike or p > 0),
                    }
                )
            cumulative += run_hours
    rows.sort(key=lambda r: (r["recorded_at"], r["equipment_code"]))
    return rows
