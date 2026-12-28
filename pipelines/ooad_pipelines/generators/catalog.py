"""Reference codes and SIMULATED parameters used by the generator.

Codes must match the reference data loaded by backend migration 0003
(tests/test_catalog.py checks this). Every number below is invented for this portfolio
project to produce plausible, internally consistent data. None of them is an official
industry, manufacturer or company parameter. See docs/simulation-assumptions.md.
"""

VESSEL_TYPES = ("PSV", "AHTS", "RSV", "OSRV", "CREW")
EQUIPMENT_TYPES = ("MAIN_ENGINE", "GENERATOR", "PUMP", "COMPRESSOR", "HYDRAULIC", "AUX")
MAINTENANCE_TYPES = ("PREVENTIVE", "CORRECTIVE", "PREDICTIVE", "INSPECTION")
COST_CATEGORIES = (
    "FUEL",
    "MAINTENANCE",
    "CREW",
    "LOGISTICS",
    "EQUIPMENT",
    "SERVICES",
    "OPERATIONS",
)
MISSION_TYPES = (
    "SUPPLY",
    "ANCHOR_HANDLING",
    "ROV_SUPPORT",
    "TOWING",
    "STANDBY_RESCUE",
    "CREW_TRANSFER",
)
OPERATING_MODES = ("transit", "dp_operation", "standby", "port")

# Same ranges as equipment_types in migration 0003:
# (temp min, temp max degC, pressure min, pressure max bar, vibration max mm/s, interval h)
EQUIPMENT_RANGES = {
    "MAIN_ENGINE": (70, 95, 3, 6, 11.2, 1000),
    "GENERATOR": (60, 90, 2, 5, 7.1, 1500),
    "PUMP": (20, 70, 2, 10, 7.1, 2000),
    "COMPRESSOR": (40, 110, 5, 30, 7.1, 1500),
    "HYDRAULIC": (30, 70, 100, 250, 4.5, 2500),
    "AUX": (20, 80, 1, 10, 7.1, 3000),
}

# Vessel characteristics by type: (deadweight t, fuel capacity m3, crew, deck area m2 or None)
VESSEL_SPECS = {
    "PSV": ((3500, 5500), (700, 1100), (18, 26), (700, 1000)),
    "AHTS": ((2500, 4500), (900, 1500), (20, 30), (450, 750)),
    "RSV": ((3000, 5000), (800, 1300), (40, 70), (600, 900)),
    "OSRV": ((2000, 3500), (500, 900), (15, 22), (400, 600)),
    "CREW": ((150, 400), (60, 150), (6, 10), None),
}

# Fuel burn in m3 per hour by vessel type and operating mode (simulated).
FUEL_RATE_M3_PER_HOUR = {
    "PSV": {"transit": 0.55, "dp_operation": 0.45, "standby": 0.15, "port": 0.04},
    "AHTS": {"transit": 0.90, "dp_operation": 0.75, "standby": 0.25, "port": 0.05},
    "RSV": {"transit": 0.50, "dp_operation": 0.60, "standby": 0.15, "port": 0.04},
    "OSRV": {"transit": 0.45, "dp_operation": 0.35, "standby": 0.12, "port": 0.03},
    "CREW": {"transit": 0.35, "dp_operation": 0.20, "standby": 0.05, "port": 0.01},
}
TRANSIT_SPEED_KNOTS = {"PSV": 11, "AHTS": 12, "RSV": 11, "OSRV": 10, "CREW": 22}

# Which missions each vessel type performs, with relative weights.
MISSIONS_BY_VESSEL_TYPE = {
    "PSV": {"SUPPLY": 1.0},
    "AHTS": {"ANCHOR_HANDLING": 0.5, "TOWING": 0.3, "SUPPLY": 0.2},
    "RSV": {"ROV_SUPPORT": 1.0},
    "OSRV": {"STANDBY_RESCUE": 1.0},
    "CREW": {"CREW_TRANSFER": 1.0},
}
# Mission duration in whole days (min, max) and the operating mode used while on location.
MISSION_PROFILE = {
    "SUPPLY": ((6, 12), "dp_operation"),
    "ANCHOR_HANDLING": ((6, 14), "dp_operation"),
    "TOWING": ((8, 20), "transit"),
    "ROV_SUPPORT": ((15, 35), "dp_operation"),
    "STANDBY_RESCUE": ((20, 40), "standby"),
    "CREW_TRANSFER": ((1, 3), "standby"),
}
PORT_GAP_DAYS = (4, 14)  # days alongside between two missions
# Direct cost of a mission per day: third-party services and logistics bought for it
# (not the vessel's own fuel, crew or maintenance, which have their own cost lines).
MISSION_DIRECT_COST_PER_DAY_USD = {
    "SUPPLY": 6_500,
    "ANCHOR_HANDLING": 11_000,
    "ROV_SUPPORT": 14_000,
    "TOWING": 9_000,
    "STANDBY_RESCUE": 3_500,
    "CREW_TRANSFER": 2_500,
}
MISSION_LOGISTICS_SHARE = 0.4  # the rest of a mission's direct cost is booked as SERVICES
FUEL_PRICE_USD_PER_M3 = (650.0, 780.0)  # band for the simulated monthly price path

# Equipment fitted on every vessel: (code suffix, type, criticality)
STANDARD_EQUIPMENT = (
    ("ME1", "MAIN_ENGINE", "critical"),
    ("ME2", "MAIN_ENGINE", "critical"),
    ("GE1", "GENERATOR", "high"),
    ("GE2", "GENERATOR", "high"),
    ("PU1", "PUMP", "medium"),
)
# Sixth item, by vessel type; AHTS also get a towing winch (seventh item).
EXTRA_EQUIPMENT = {
    "PSV": (("CO1", "COMPRESSOR", "medium"),),
    "AHTS": (("HY1", "HYDRAULIC", "high"), ("AX1", "AUX", "high")),
    "RSV": (("HY1", "HYDRAULIC", "high"),),
    "OSRV": (("AX1", "AUX", "medium"),),
    "CREW": (("CO1", "COMPRESSOR", "low"),),
}
EQUIPMENT_NAMES = {
    "MAIN_ENGINE": "Main engine",
    "GENERATOR": "Diesel generator",
    "PUMP": "Fire and bilge pump",
    "COMPRESSOR": "Air compressor",
    "HYDRAULIC": "Hydraulic power unit",
    "AUX": "Towing winch",
}
# Fictitious brands. Invented names, checked to describe no real company in this project.
MANUFACTURERS = (
    "Nordvik Marine Works",
    "Austral Power Systems",
    "Kestrel Engineering",
    "Bluewater Machinery",
    "Tidewell Industrial",
)
FAILURE_MODES = {
    "MAIN_ENGINE": ("Fuel injector failure", "Turbocharger bearing wear", "Cooling water leak"),
    "GENERATOR": ("Voltage regulator fault", "Bearing wear", "Overheating"),
    "PUMP": ("Mechanical seal leak", "Impeller wear", "Motor fault"),
    "COMPRESSOR": ("Valve failure", "Overheating", "Pressure switch fault"),
    "HYDRAULIC": ("Hose rupture", "Pump cavitation", "Oil contamination"),
    "AUX": ("Brake band wear", "Hydraulic motor fault", "Gearbox noise"),
}

# Vessel names: adjective + seabird, combined at random. Invented, not real vessels.
NAME_PREFIXES = (
    "Atlantic",
    "Austral",
    "Boreal",
    "Coral",
    "Pelagic",
    "Tidal",
    "Southern",
    "Silver",
    "Northern",
    "Golden",
)
NAME_BIRDS = (
    "Albatross",
    "Petrel",
    "Gannet",
    "Tern",
    "Shearwater",
    "Frigate",
    "Cormorant",
    "Skua",
    "Puffin",
    "Kittiwake",
    "Osprey",
    "Heron",
)
HOME_PORTS = ("Base Alfa (fictitious)", "Base Bravo (fictitious)", "Base Charlie (fictitious)")
OFFSHORE_UNITS = tuple(
    f"Unit {kind}-{n:02d} (fictitious)" for kind in ("FPSO", "SS") for n in range(1, 9)
)

CREW_DAY_RATE_USD = 450.0  # cost per crew member per day aboard
MAINTENANCE_LABOR_RATE_USD = 95.0  # per technician hour
PORT_DUES_PER_DAY_USD = 350.0
HEAD_OFFICE_MONTHLY_USD = 25_000.0  # fleet management overhead, not tied to one vessel

# --- HSE (step 7.6). SIMULATED: chosen so a year of the fleet gives a handful of lost-time
# injuries and a few hundred reports. Not statistics of any real fleet, company or regulator.

HSE_HOURS_PER_PERSON_DAY = 12.0  # one shift worked per person per day on board
# Share of the crew capacity on board, by what the vessel does that day: (min, max).
HSE_CREW_ON_BOARD = {
    "mission": (0.85, 1.0),
    "port": (0.6, 0.8),
    "dry_dock": (0.2, 0.3),
    "inactive": (0.0, 0.0),
}
# Events per 200,000 worked hours, by type (the denominator used by the rates in step 7.7).
HSE_RATES_PER_200K = {
    "observation": 60.0,
    "near_miss": 15.0,
    "first_aid": 3.0,
    "medical_treatment": 1.2,
    "lost_time_injury": 0.5,
    "property_damage": 1.5,
    "environmental": 0.6,
}
HSE_HOTSPOT_FACTOR = 2.5  # one vessel reports this many times more events (a planted fact)
# (weight of low, medium, high) by type; near misses are rated by what could have happened.
HSE_SEVERITY = {
    "observation": (1.0, 0.0, 0.0),
    "near_miss": (0.55, 0.35, 0.10),
    "first_aid": (1.0, 0.0, 0.0),
    "medical_treatment": (0.0, 1.0, 0.0),
    "lost_time_injury": (0.0, 0.0, 1.0),
    "property_damage": (0.5, 0.4, 0.1),
    "environmental": (0.6, 0.35, 0.05),
}
HSE_DAYS_TO_CLOSE = {"low": (2, 10), "medium": (7, 30), "high": (20, 60)}
HSE_TITLES = {
    "observation": (
        "Walkway on main deck partly blocked by cargo straps",
        "Crew member without gloves during mooring rope handling",
        "Loose grating near the engine room entrance",
        "Lifebuoy light not working on the port side",
        "Chemical drum stored without its label",
        "Handrail missing on the access ladder to the bridge deck",
    ),
    "near_miss": (
        "Container swung close to a deck crew member during lifting",
        "Dropped shackle landed near the work area",
        "Unexpected movement while holding position next to the unit",
        "Hose under pressure came loose during fuel transfer",
        "Slip on wet deck plate, no fall",
        "Mooring line parted under tension, nobody in the snap-back zone",
    ),
    "first_aid": (
        "Small cut on the hand while opening a crate",
        "Minor burn from a hot pipe in the engine room",
        "Bruised arm after contact with a door",
    ),
    "medical_treatment": (
        "Wrist sprain after a fall on the stairs, treated ashore",
        "Eye irritation from a splash during cleaning, treated by a doctor",
    ),
    "lost_time_injury": (
        "Fractured finger caught between cargo and rail",
        "Back injury while handling a heavy load",
        "Ankle fracture after a fall from a ladder",
    ),
    "property_damage": (
        "Contact with the unit's fender during approach",
        "Crane hook damaged a container on deck",
        "Equipment damaged by water ingress",
    ),
    "environmental": (
        "Small hydraulic oil drip to the sea from a deck crane",
        "Overflow from a bilge tank contained on deck",
        "Black smoke from the exhaust above the limit set on board",
    ),
}
