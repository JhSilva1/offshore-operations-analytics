"""Fuel records, the operating cost ledger and monthly budgets."""

import calendar
from collections import defaultdict
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

import numpy as np

from ooad_pipelines.generators import catalog
from ooad_pipelines.generators.equipment_health import Order
from ooad_pipelines.generators.simulation import World

CENT = Decimal("0.01")


def money(value: float | Decimal) -> Decimal:
    """Round like PostgreSQL NUMERIC: half away from zero, 2 decimals."""
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def fuel_cost(consumed_m3: float, price_usd_per_m3: float) -> Decimal:
    """Same formula as the generated column fuel_records.fuel_cost_usd."""
    return money(Decimal(str(consumed_m3)) * Decimal(str(price_usd_per_m3)))


def _month_starts(world: World) -> list[date]:
    months = []
    current = world.config.start
    while current < world.config.end:
        months.append(current)
        current = (current.replace(day=28) + timedelta(days=4)).replace(day=1)
    return months


def build_fuel(world: World, rng: np.random.Generator) -> list[dict]:
    low, high = catalog.FUEL_PRICE_USD_PER_M3
    price = float(rng.uniform(690, 740))
    prices: dict[tuple[int, int], float] = {}
    for month in _month_starts(world):
        prices[(month.year, month.month)] = round(price, 2)
        price = float(np.clip(price + rng.normal(0, 18), low, high))

    # One vessel starts burning more fuel half-way through the period (simulated engine
    # or hull problem), so fuel-efficiency analysis has something real to find.
    pool = [v for v in world.vessels if v.vessel_type == "PSV" and v.laid_up_from is None]
    deviating = pool[int(rng.integers(len(pool)))]
    deviation_from = world.config.days // 2 + int(rng.integers(-20, 21))
    world.truth["fuel_deviation"] = {
        "vessel_code": deviating.code,
        "from_date": str(world.day_to_date(deviation_from)),
        "factor": 1.18,
    }

    rows: list[dict] = []
    for vessel in world.vessels:
        rates = catalog.FUEL_RATE_M3_PER_HOUR[vessel.vessel_type]
        for day, plan in enumerate(world.plan[vessel.code]):
            record_date = world.day_to_date(day)
            factor = vessel.efficiency
            if vessel is deviating and day >= deviation_from:
                factor *= 1.18
            for mode, hours in plan.modes:
                consumed = rates[mode] * hours * factor * float(rng.normal(1.0, 0.05))
                distance = None
                if mode == "transit":
                    speed = catalog.TRANSIT_SPEED_KNOTS[vessel.vessel_type]
                    distance = round(hours * speed * float(rng.uniform(0.85, 1.0)), 1)
                rows.append(
                    {
                        "vessel_code": vessel.code,
                        "record_date": record_date,
                        "operating_mode": mode,
                        "operating_hours": hours,
                        "fuel_type": "MGO",
                        "fuel_consumed_m3": round(max(consumed, 0.0), 3),
                        "fuel_price_usd_per_m3": prices[(record_date.year, record_date.month)],
                        "distance_nm": distance,
                        "mission_code": plan.mission_code,
                    }
                )
    rows.sort(key=lambda r: (r["record_date"], r["vessel_code"], r["operating_mode"]))
    return rows


def _cost_row(
    vessel_code: str | None,
    category: str,
    cost_center: str,
    incurred_on: date,
    amount: Decimal,
    description: str,
    **links: object,
) -> dict:
    return {
        "vessel_code": vessel_code,
        "cost_category_code": category,
        "cost_center": cost_center,
        "incurred_on": incurred_on,
        "amount": amount,
        "currency": "USD",
        "description": description,
        "maintenance_order_code": links.get("maintenance_order_code"),
        "fuel_record_date": links.get("fuel_record_date"),
        "fuel_operating_mode": links.get("fuel_operating_mode"),
        "source": "generated",
    }


def build_costs(
    world: World, fuel: list[dict], orders: list[Order], rng: np.random.Generator
) -> list[dict]:
    vessels = {v.code: v for v in world.vessels}
    equipment_vessel = {e.code: e.vessel_code for e in world.equipment}

    def center(code: str) -> str:
        return f"CC-{vessels[code].vessel_type}"

    rows: list[dict] = []
    # FUEL: one ledger line per fuel record, same amount as the record's computed cost.
    for record in fuel:
        rows.append(
            _cost_row(
                record["vessel_code"],
                "FUEL",
                center(record["vessel_code"]),
                record["record_date"],
                fuel_cost(record["fuel_consumed_m3"], record["fuel_price_usd_per_m3"]),
                f"MGO - {record['operating_mode']}",
                fuel_record_date=record["record_date"],
                fuel_operating_mode=record["operating_mode"],
            )
        )
    # MAINTENANCE: one line per completed order (labour + parts).
    for order in orders:
        if order.status != "completed":
            continue
        vessel_code = equipment_vessel[order.equipment_code]
        rows.append(
            _cost_row(
                vessel_code,
                "MAINTENANCE",
                center(vessel_code),
                order.completed_at.date(),
                money(order.labor_cost) + money(order.parts_cost),
                f"{order.maintenance_type.title()} order {order.code}",
                maintenance_order_code=order.code,
            )
        )
    # LOGISTICS and SERVICES: a mission's direct cost, split between the two.
    for mission in world.missions:
        if mission.actual_cost_usd is None:
            continue
        total = money(mission.actual_cost_usd)
        code = mission.vessel_code
        if mission.status == "cancelled":
            rows.append(
                _cost_row(
                    code,
                    "SERVICES",
                    center(code),
                    world.day_to_date(min(mission.start_day, world.config.days - 1)),
                    total,
                    f"Mobilisation for cancelled mission {mission.code}",
                )
            )
            continue
        logistics = money(total * Decimal(str(catalog.MISSION_LOGISTICS_SHARE)))
        incurred = mission.actual_end.date()
        rows.append(
            _cost_row(
                code, "LOGISTICS", center(code), incurred, logistics, f"Mission {mission.code}"
            )
        )
        rows.append(
            _cost_row(
                code,
                "SERVICES",
                center(code),
                incurred,
                total - logistics,
                f"Mission {mission.code}",
            )
        )
    # CREW and OPERATIONS (port dues): one line per vessel and month.
    for month in _month_starts(world):
        last_day = month.replace(day=calendar.monthrange(month.year, month.month)[1])
        first = (month - world.config.start).days
        span = range(first, first + (last_day - month).days + 1)
        for vessel in world.vessels:
            plan = world.plan[vessel.code]
            crew_days = 0.0
            port_days = 0
            for day in span:
                state = plan[day].state
                crew_days += {"dry_dock": 0.5, "inactive": 0.15}.get(state, 0.8)
                port_days += state == "port"
            crew = money(crew_days * vessel.crew_capacity * catalog.CREW_DAY_RATE_USD)
            rows.append(
                _cost_row(vessel.code, "CREW", center(vessel.code), last_day, crew, "Crew payroll")
            )
            if port_days:
                dues = money(port_days * catalog.PORT_DUES_PER_DAY_USD)
                rows.append(
                    _cost_row(
                        vessel.code,
                        "OPERATIONS",
                        center(vessel.code),
                        last_day,
                        dues,
                        f"Port dues, {port_days} days alongside",
                    )
                )
        rows.append(
            _cost_row(
                None,
                "OPERATIONS",
                "CC-HQ",
                last_day,
                money(catalog.HEAD_OFFICE_MONTHLY_USD * float(rng.uniform(0.95, 1.05))),
                "Fleet management overhead",
            )
        )
    # EQUIPMENT: spare parts and tools bought for each vessel, a few times a year.
    for vessel in world.vessels:
        for _ in range(int(rng.integers(2, 5))):
            day = int(rng.integers(0, world.config.days))
            rows.append(
                _cost_row(
                    vessel.code,
                    "EQUIPMENT",
                    center(vessel.code),
                    world.day_to_date(day),
                    money(float(rng.uniform(5_000, 60_000))),
                    "Spare parts purchase",
                )
            )
    rows.sort(
        key=lambda r: (
            r["incurred_on"],
            r["vessel_code"] or "",
            r["cost_category_code"],
            r["description"],
        )
    )
    return rows


def build_budgets(world: World, costs: list[dict], rng: np.random.Generator) -> list[dict]:
    """Monthly budget per vessel and category.

    Simplification: each budget is one twelfth of the year's simulated spend for that vessel
    and category, +/- 8%. A real budget is set before the year starts; this keeps budget and
    actual on the same scale so the variance analysis has realistic values.
    """
    yearly: dict[tuple[str, str], Decimal] = defaultdict(Decimal)
    for row in costs:
        if row["vessel_code"]:
            yearly[(row["vessel_code"], row["cost_category_code"])] += row["amount"]
    rows: list[dict] = []
    months = _month_starts(world)
    for vessel in world.vessels:
        for category in catalog.COST_CATEGORIES:
            monthly = yearly[(vessel.code, category)] / len(months)
            for month in months:
                amount = monthly * Decimal(str(round(float(rng.uniform(0.92, 1.08)), 4)))
                rows.append(
                    {
                        "vessel_code": vessel.code,
                        "cost_category_code": category,
                        "budget_month": month,
                        "amount": (amount / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
                        * 100,
                        "currency": "USD",
                    }
                )
    return rows
