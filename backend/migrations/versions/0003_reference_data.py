"""Reference data: roles, permissions, vessel/equipment/maintenance/mission types, cost categories.

These catalogs change rarely and every environment needs them, so they travel with the
schema as a data migration. Table definitions below are frozen copies (sa.table), not the
ORM models: a migration must keep working even after the models change.

Equipment ranges are SIMULATED values invented for this portfolio project. They are not
manufacturer data and not official industry parameters.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-16
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ROLES = [
    ("Administrator", "Full access, including users and the audit trail."),
    ("Operations Manager", "Runs the fleet: vessels, missions, costs and alerts."),
    ("Maintenance Analyst", "Plans and records maintenance; manages equipment and alerts."),
    ("Data Analyst", "Reads every operational dataset and exports reports."),
    ("Viewer", "Read-only access to operational dashboards; no cost details."),
]

PERMISSIONS = [
    ("dashboard:read", "View the executive dashboard and its totals"),
    ("vessels:read", "View vessels"),
    ("vessels:write", "Create and edit vessels"),
    ("equipment:read", "View equipment and readings"),
    ("equipment:write", "Create and edit equipment"),
    ("maintenance:read", "View maintenance orders"),
    ("maintenance:write", "Create and edit maintenance orders"),
    ("fuel:read", "View fuel consumption"),
    ("costs:read", "View detailed operating costs and budgets"),
    ("costs:write", "Create and edit costs and budgets"),
    ("missions:read", "View missions"),
    ("missions:write", "Create and edit missions"),
    ("alerts:read", "View alerts"),
    ("alerts:write", "Acknowledge and resolve alerts"),
    ("reports:export", "Export data as CSV"),
    ("ai:use", "Ask questions to the AI assistant"),
    ("users:read", "View user accounts"),
    ("users:write", "Create, edit and deactivate user accounts"),
    ("audit:read", "View the audit trail"),
]

_ALL_READS_EXCEPT_ADMIN = [
    "dashboard:read",
    "vessels:read",
    "equipment:read",
    "maintenance:read",
    "fuel:read",
    "costs:read",
    "missions:read",
    "alerts:read",
]

ROLE_PERMISSIONS = {
    "Administrator": [code for code, _ in PERMISSIONS],
    "Operations Manager": _ALL_READS_EXCEPT_ADMIN
    + [
        "vessels:write",
        "missions:write",
        "costs:write",
        "alerts:write",
        "reports:export",
        "ai:use",
    ],
    "Maintenance Analyst": _ALL_READS_EXCEPT_ADMIN
    + ["equipment:write", "maintenance:write", "alerts:write", "reports:export", "ai:use"],
    "Data Analyst": _ALL_READS_EXCEPT_ADMIN + ["reports:export", "ai:use"],
    "Viewer": [
        "dashboard:read",
        "vessels:read",
        "equipment:read",
        "maintenance:read",
        "fuel:read",
        "missions:read",
        "alerts:read",
    ],
}

VESSEL_TYPES = [
    (
        "PSV",
        "Platform Supply Vessel",
        "Carries cargo to offshore units: containers and pipes on deck, plus fuel, water "
        "and drilling fluids in tanks.",
    ),
    (
        "AHTS",
        "Anchor Handling Tug Supply",
        "Powerful tug that sets and recovers anchors of rigs, tows units between locations "
        "and can also carry supplies.",
    ),
    (
        "RSV",
        "ROV Support Vessel",
        "Operates remotely operated vehicles (ROVs) for subsea inspection, maintenance "
        "and intervention.",
    ),
    (
        "OSRV",
        "Oil Spill Response Vessel",
        "Stays on standby near offshore units with booms and skimmers to contain and "
        "recover oil spills.",
    ),
    (
        "CREW",
        "Crew Boat",
        "Fast vessel that transfers personnel and light cargo between the base and offshore units.",
    ),
]

# code, name, temp min/max (degC), pressure min/max (bar), vibration max (mm/s), interval (h)
EQUIPMENT_TYPES = [
    ("MAIN_ENGINE", "Main engine", 70, 95, 3, 6, 11.2, 1000),
    ("GENERATOR", "Diesel generator", 60, 90, 2, 5, 7.1, 1500),
    ("PUMP", "Centrifugal pump", 20, 70, 2, 10, 7.1, 2000),
    ("COMPRESSOR", "Air compressor", 40, 110, 5, 30, 7.1, 1500),
    ("HYDRAULIC", "Hydraulic power unit", 30, 70, 100, 250, 4.5, 2500),
    ("AUX", "Deck machinery (winch, crane)", 20, 80, 1, 10, 7.1, 3000),
]

MAINTENANCE_TYPES = [
    ("PREVENTIVE", "Preventive maintenance", True),
    ("CORRECTIVE", "Corrective maintenance", False),
    ("PREDICTIVE", "Predictive maintenance", True),
    ("INSPECTION", "Inspection", True),
]

COST_CATEGORIES = [
    ("FUEL", "Fuel"),
    ("MAINTENANCE", "Maintenance"),
    ("CREW", "Crew"),
    ("LOGISTICS", "Logistics"),
    ("EQUIPMENT", "Equipment"),
    ("SERVICES", "Third-party services"),
    ("OPERATIONS", "General operations"),
]

MISSION_TYPES = [
    ("SUPPLY", "Supply run"),
    ("ANCHOR_HANDLING", "Anchor handling"),
    ("ROV_SUPPORT", "ROV support"),
    ("TOWING", "Towing"),
    ("STANDBY_RESCUE", "Standby and rescue"),
    ("CREW_TRANSFER", "Crew transfer"),
]

roles = sa.table("roles", sa.column("name", sa.String), sa.column("description", sa.Text))
permissions = sa.table(
    "permissions", sa.column("code", sa.String), sa.column("description", sa.Text)
)
vessel_types = sa.table(
    "vessel_types",
    sa.column("code", sa.String),
    sa.column("name", sa.String),
    sa.column("description", sa.Text),
)
equipment_types = sa.table(
    "equipment_types",
    sa.column("code", sa.String),
    sa.column("name", sa.String),
    sa.column("temperature_min_c", sa.Numeric),
    sa.column("temperature_max_c", sa.Numeric),
    sa.column("pressure_min_bar", sa.Numeric),
    sa.column("pressure_max_bar", sa.Numeric),
    sa.column("vibration_max_mm_s", sa.Numeric),
    sa.column("maintenance_interval_hours", sa.Integer),
)
maintenance_types = sa.table(
    "maintenance_types",
    sa.column("code", sa.String),
    sa.column("name", sa.String),
    sa.column("is_planned", sa.Boolean),
)
cost_categories = sa.table(
    "cost_categories", sa.column("code", sa.String), sa.column("name", sa.String)
)
mission_types = sa.table(
    "mission_types", sa.column("code", sa.String), sa.column("name", sa.String)
)


def upgrade() -> None:
    op.bulk_insert(roles, [{"name": n, "description": d} for n, d in ROLES])
    op.bulk_insert(permissions, [{"code": c, "description": d} for c, d in PERMISSIONS])

    connection = op.get_bind()
    for role_name, codes in ROLE_PERMISSIONS.items():
        connection.execute(
            sa.text(
                "INSERT INTO role_permissions (role_id, permission_id) "
                "SELECT r.id, p.id FROM roles r JOIN permissions p ON p.code = ANY(:codes) "
                "WHERE r.name = :role_name"
            ),
            {"codes": codes, "role_name": role_name},
        )

    op.bulk_insert(
        vessel_types, [{"code": c, "name": n, "description": d} for c, n, d in VESSEL_TYPES]
    )
    op.bulk_insert(
        equipment_types,
        [
            {
                "code": code,
                "name": name,
                "temperature_min_c": t_min,
                "temperature_max_c": t_max,
                "pressure_min_bar": p_min,
                "pressure_max_bar": p_max,
                "vibration_max_mm_s": vib,
                "maintenance_interval_hours": interval,
            }
            for code, name, t_min, t_max, p_min, p_max, vib, interval in EQUIPMENT_TYPES
        ],
    )
    op.bulk_insert(
        maintenance_types,
        [{"code": c, "name": n, "is_planned": planned} for c, n, planned in MAINTENANCE_TYPES],
    )
    op.bulk_insert(cost_categories, [{"code": c, "name": n} for c, n in COST_CATEGORIES])
    op.bulk_insert(mission_types, [{"code": c, "name": n} for c, n in MISSION_TYPES])


def downgrade() -> None:
    # Fails on purpose (foreign key RESTRICT) if operational data already uses these rows:
    # reference data must not disappear from under real records.
    op.execute("DELETE FROM mission_types")
    op.execute("DELETE FROM cost_categories")
    op.execute("DELETE FROM maintenance_types")
    op.execute("DELETE FROM equipment_types")
    op.execute("DELETE FROM vessel_types")
    op.execute("DELETE FROM role_permissions")
    op.execute("DELETE FROM permissions")
    op.execute("DELETE FROM roles")
