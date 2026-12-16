"""The data model enforces the business rules, not only the application.

Each test tries to break one rule directly in PostgreSQL and expects the database to refuse.
All changes are rolled back after each test (see the `db` fixture in conftest.py).
"""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from app.db.all_models import Base
from app.modules.audit.models import AuditLog
from app.modules.auth.models import Role, User
from app.modules.costs.models import CostBudget, CostCategory
from app.modules.equipment.models import Equipment, EquipmentType
from app.modules.fleet.models import Vessel, VesselType
from app.modules.fuel.models import FuelRecord
from app.modules.maintenance.models import MaintenanceOrder, MaintenanceType
from app.modules.missions.models import Mission, MissionType

pytestmark = pytest.mark.integration

T0 = datetime(2026, 3, 1, 8, 0, tzinfo=UTC)


# ---------------------------------------------------------------- builders


def _by_code(db: Session, model, code: str):
    return db.scalars(select(model).where(model.code == code)).one()


def make_vessel(db: Session, code: str = "SIM-PSV-01", name: str = "Atlantic Test") -> Vessel:
    vessel = Vessel(
        code=code,
        name=name,
        vessel_type_id=_by_code(db, VesselType, "PSV").id,
        status="operating",
        deadweight_t=Decimal("4500"),
        fuel_capacity_m3=Decimal("900"),
        crew_capacity=24,
        build_year=2012,
        home_port="Base Alfa (fictitious)",
    )
    db.add(vessel)
    db.flush()
    return vessel


def make_equipment(db: Session, vessel: Vessel) -> Equipment:
    equipment = Equipment(
        code="SIM-PSV-01-ME1",
        vessel_id=vessel.id,
        equipment_type_id=_by_code(db, EquipmentType, "MAIN_ENGINE").id,
        name="Main engine 1",
        manufacturer="Fictitious Marine Works",
        installed_on=date(2012, 5, 1),
        criticality="critical",
    )
    db.add(equipment)
    db.flush()
    return equipment


def make_mission(db: Session, vessel: Vessel, code: str, start: datetime, hours: int, **extra):
    mission = Mission(
        code=code,
        vessel_id=vessel.id,
        mission_type_id=_by_code(db, MissionType, "SUPPLY").id,
        planned_start=start,
        planned_end=start + timedelta(hours=hours),
        estimated_cost_usd=Decimal("50000"),
        origin="Base Alfa (fictitious)",
        destination="Unit FPSO-01 (fictitious)",
        **extra,
    )
    db.add(mission)
    db.flush()
    return mission


def expect_rejected(db: Session, error=IntegrityError) -> None:
    """Flush pending changes and assert that PostgreSQL refuses them."""
    with pytest.raises(error):
        db.flush()
    db.rollback()


# ---------------------------------------------------------------- structure


def test_all_20_tables_exist(db):
    count = db.execute(
        text(
            "SELECT count(*) FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_name <> 'alembic_version'"
        )
    ).scalar_one()

    assert count == 20


def test_models_and_migrations_describe_the_same_schema(db):
    # Same check as `alembic check`: if a model changes without a migration, this fails.
    context = MigrationContext.configure(db.connection(), opts={"compare_type": True})

    assert compare_metadata(context, Base.metadata) == []


def test_reference_data_is_loaded(db):
    counts = db.execute(
        text(
            "SELECT (SELECT count(*) FROM roles), (SELECT count(*) FROM permissions), "
            "(SELECT count(*) FROM vessel_types), (SELECT count(*) FROM equipment_types), "
            "(SELECT count(*) FROM maintenance_types), (SELECT count(*) FROM cost_categories), "
            "(SELECT count(*) FROM mission_types)"
        )
    ).one()

    assert tuple(counts) == (5, 19, 5, 6, 4, 7, 6)


def test_viewer_can_only_read_and_cannot_see_cost_details(db):
    viewer = db.scalars(select(Role).where(Role.name == "Viewer")).one()
    codes = {permission.code for permission in viewer.permissions}

    assert codes, "Viewer must have permissions"
    assert all(code.endswith(":read") for code in codes)
    assert "costs:read" not in codes


def test_only_administrator_manages_users_and_reads_audit(db):
    rows = db.execute(
        text(
            "SELECT DISTINCT r.name FROM roles r "
            "JOIN role_permissions rp ON rp.role_id = r.id "
            "JOIN permissions p ON p.id = rp.permission_id "
            "WHERE p.code IN ('users:write', 'users:read', 'audit:read')"
        )
    ).scalars()

    assert set(rows) == {"Administrator"}


def test_maintenance_types_split_planned_and_unplanned(db):
    corrective = _by_code(db, MaintenanceType, "CORRECTIVE")
    preventive = _by_code(db, MaintenanceType, "PREVENTIVE")

    assert corrective.is_planned is False
    assert preventive.is_planned is True


# ---------------------------------------------------------------- business rules


def test_vessel_code_must_be_marked_as_simulated(db):
    db.add(
        Vessel(
            code="PSV-REAL-01",
            name="Not simulated",
            vessel_type_id=_by_code(db, VesselType, "PSV").id,
            deadweight_t=Decimal("4500"),
            fuel_capacity_m3=Decimal("900"),
            crew_capacity=24,
            build_year=2012,
            home_port="Base Alfa (fictitious)",
        )
    )
    expect_rejected(db)


def test_vessel_cannot_run_two_overlapping_missions(db):
    vessel = make_vessel(db)
    make_mission(db, vessel, "SIM-MS-0001", T0, hours=48)

    db.add(
        Mission(
            code="SIM-MS-0002",
            vessel_id=vessel.id,
            mission_type_id=_by_code(db, MissionType, "SUPPLY").id,
            planned_start=T0 + timedelta(hours=24),  # starts in the middle of the first one
            planned_end=T0 + timedelta(hours=72),
            estimated_cost_usd=Decimal("40000"),
            origin="Base Alfa (fictitious)",
            destination="Unit FPSO-02 (fictitious)",
        )
    )
    expect_rejected(db)


def test_back_to_back_and_cancelled_missions_are_allowed(db):
    vessel = make_vessel(db)
    make_mission(db, vessel, "SIM-MS-0001", T0, hours=48)

    # Starts exactly when the first ends: ranges are [start, end), so no overlap.
    make_mission(db, vessel, "SIM-MS-0002", T0 + timedelta(hours=48), hours=24)
    # Overlaps, but cancelled missions do not occupy the vessel.
    make_mission(db, vessel, "SIM-MS-0003", T0, hours=12, status="cancelled")


def test_fuel_record_cannot_exceed_24_hours_in_a_day(db):
    vessel = make_vessel(db)
    db.add(
        FuelRecord(
            vessel_id=vessel.id,
            record_date=date(2026, 3, 1),
            operating_mode="transit",
            operating_hours=Decimal("25"),
            fuel_consumed_m3=Decimal("10"),
            fuel_price_usd_per_m3=Decimal("700"),
        )
    )
    expect_rejected(db)


def test_fuel_cost_is_calculated_by_the_database(db):
    vessel = make_vessel(db)
    record = FuelRecord(
        vessel_id=vessel.id,
        record_date=date(2026, 3, 1),
        operating_mode="dp_operation",
        operating_hours=Decimal("12"),
        fuel_consumed_m3=Decimal("8.5"),
        fuel_price_usd_per_m3=Decimal("720.40"),
    )
    db.add(record)
    db.flush()
    db.refresh(record)

    assert record.fuel_cost_usd == Decimal("6123.40")


def test_budget_month_must_start_on_day_1(db):
    vessel = make_vessel(db)
    db.add(
        CostBudget(
            vessel_id=vessel.id,
            cost_category_id=_by_code(db, CostCategory, "FUEL").id,
            budget_month=date(2026, 3, 15),
            amount=Decimal("100000"),
        )
    )
    expect_rejected(db)


def test_completed_maintenance_order_needs_completion_date(db):
    equipment = make_equipment(db, make_vessel(db))
    db.add(
        MaintenanceOrder(
            code="SIM-MO-0001",
            equipment_id=equipment.id,
            maintenance_type_id=_by_code(db, MaintenanceType, "CORRECTIVE").id,
            priority="high",
            status="completed",
            title="Replace fuel injector",
            opened_at=T0,
            started_at=T0 + timedelta(hours=2),
        )
    )
    expect_rejected(db)


def test_user_email_is_unique_ignoring_case(db):
    viewer = db.scalars(select(Role).where(Role.name == "Viewer")).one()
    fake_hash = "not-a-real-hash"  # the column only needs a value here
    db.add(
        User(email="ana@example.com", full_name="Ana", password_hash=fake_hash, role_id=viewer.id)
    )
    db.flush()

    db.add(
        User(email="ANA@example.com", full_name="Ana 2", password_hash=fake_hash, role_id=viewer.id)
    )
    expect_rejected(db)


def test_audit_log_rows_cannot_be_changed_or_deleted(db):
    entry = AuditLog(action="LOGIN")
    db.add(entry)
    db.flush()

    with pytest.raises(DBAPIError, match="append-only"):
        db.execute(text("UPDATE audit_logs SET action = 'LOGOUT' WHERE id = :id"), {"id": entry.id})
    db.rollback()

    entry = AuditLog(action="LOGIN")
    db.add(entry)
    db.flush()
    with pytest.raises(DBAPIError, match="append-only"):
        db.execute(text("DELETE FROM audit_logs WHERE id = :id"), {"id": entry.id})
    db.rollback()
