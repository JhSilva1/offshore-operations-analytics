"""Equipment use cases: list, detail with health against simulated ranges, reading series, CSV."""

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.core.csv_export import EXPORT_LIMIT, to_csv
from app.domain.equipment import Ranges, health, reading_flags
from app.modules.audit import service as audit
from app.modules.auth.models import User
from app.modules.auth.service import ClientInfo
from app.modules.equipment import repository
from app.modules.equipment.models import Equipment, EquipmentAnomaly, EquipmentReading
from app.modules.equipment.schemas import (
    AnomalyOut,
    AnomalySeries,
    EquipmentDetail,
    EquipmentOut,
    LatestReading,
    NormalRanges,
    ReadingOut,
    ReadingSeries,
)

DEFAULT_WINDOW = timedelta(days=30)
MAX_WINDOW = timedelta(days=366)
EXPORT_COLUMNS = (
    "code", "name", "vessel_code", "equipment_type", "manufacturer", "criticality", "status",
    "operating_hours", "installed_on", "last_maintenance_at", "next_maintenance_due_at",
)  # fmt: skip


class EquipmentNotFoundError(Exception):
    pass


class ReadingWindowError(ValueError):
    pass


def to_out(item: Equipment) -> EquipmentOut:
    return EquipmentOut(
        code=item.code,
        name=item.name,
        vessel_code=item.vessel.code,
        equipment_type=item.equipment_type.code,
        manufacturer=item.manufacturer,
        criticality=item.criticality,
        status=item.status,
        operating_hours=item.operating_hours,
        installed_on=item.installed_on,
        last_maintenance_at=item.last_maintenance_at,
        next_maintenance_due_at=item.next_maintenance_due_at,
    )


def _ranges(item: Equipment) -> NormalRanges:
    kind = item.equipment_type
    return NormalRanges(
        temperature_min_c=kind.temperature_min_c,
        temperature_max_c=kind.temperature_max_c,
        pressure_min_bar=kind.pressure_min_bar,
        pressure_max_bar=kind.pressure_max_bar,
        vibration_max_mm_s=kind.vibration_max_mm_s,
        maintenance_interval_hours=kind.maintenance_interval_hours,
    )


def _reading(row: EquipmentReading) -> ReadingOut:
    return ReadingOut(
        recorded_at=row.recorded_at,
        temperature_c=row.temperature_c,
        pressure_bar=row.pressure_bar,
        vibration_mm_s=row.vibration_mm_s,
        operating_hours=row.operating_hours,
    )


def _get(session: Session, code: str) -> Equipment:
    item = repository.get_by_code(session, code)
    if item is None:
        raise EquipmentNotFoundError(f"Equipment {code} not found")
    return item


def list_equipment(
    session: Session, filters: dict[str, Any], sort: str, descending: bool, offset: int, limit: int
):
    items, total = repository.list_equipment(session, filters, sort, descending, offset, limit)
    return [to_out(item) for item in items], total


def get_detail(session: Session, code: str) -> EquipmentDetail:
    item = _get(session, code)
    ranges = _ranges(item)
    latest = repository.latest_reading(session, item.id)
    latest_out = None
    flags = None
    if latest is not None:
        flags = reading_flags(
            latest.temperature_c,
            latest.pressure_bar,
            latest.vibration_mm_s,
            Ranges(**ranges.model_dump(exclude={"maintenance_interval_hours"})),
        )
        latest_out = LatestReading(**_reading(latest).model_dump(), flags=flags)
    recent = 0
    if latest is not None:
        until = latest.recorded_at + timedelta(seconds=1)
        recent = repository.anomaly_count(session, item.id, until - DEFAULT_WINDOW, until)
    return EquipmentDetail(
        **to_out(item).model_dump(),
        vessel_name=item.vessel.name,
        equipment_type_name=item.equipment_type.name,
        normal_ranges=ranges,
        latest_reading=latest_out,
        health=health(flags),
        open_maintenance_orders=repository.open_order_count(session, item.id),
        anomalies_last_30_days=recent,
    )


def _window(
    session: Session, item: Equipment, start: datetime | None, end: datetime | None
) -> tuple[datetime, datetime]:
    """[start, end) checked. Without bounds: the 30 days up to the latest reading."""
    if end is None:
        latest = repository.latest_reading(session, item.id)
        if start is not None:
            end = start + DEFAULT_WINDOW
        elif latest is not None:
            end = latest.recorded_at + timedelta(seconds=1)
        else:
            end = datetime.now(UTC)
    start = start or end - DEFAULT_WINDOW
    if start.tzinfo is None or end.tzinfo is None:
        raise ReadingWindowError("start and end need a time zone, e.g. 2026-11-01T00:00:00Z")
    if end <= start:
        raise ReadingWindowError("end must be after start (end is exclusive)")
    if end - start > MAX_WINDOW:
        raise ReadingWindowError("the window can be at most 366 days")
    return start, end


def get_readings(
    session: Session, code: str, start: datetime | None, end: datetime | None, limit: int
) -> ReadingSeries:
    """Readings in [start, end). Without bounds: the 30 days up to the latest reading."""
    item = _get(session, code)
    start, end = _window(session, item, start, end)
    rows = repository.readings(session, item.id, start, end, limit)
    return ReadingSeries(
        equipment_code=item.code,
        start=start,
        end=end,
        normal_ranges=_ranges(item),
        readings=[_reading(row) for row in rows[:limit]],
        truncated=len(rows) > limit,
    )


def _anomaly(row: EquipmentAnomaly) -> AnomalyOut:
    return AnomalyOut(
        recorded_at=row.recorded_at,
        kind=row.kind,
        sensor=row.sensor,
        value=row.value,
        baseline=row.baseline,
        score=row.score,
    )


def get_anomalies(
    session: Session, code: str, start: datetime | None, end: datetime | None, limit: int
) -> AnomalySeries:
    """Readings flagged by the anomaly detection, same window rules as get_readings."""
    item = _get(session, code)
    start, end = _window(session, item, start, end)
    rows = repository.anomalies(session, item.id, start, end, limit)
    return AnomalySeries(
        equipment_code=item.code,
        start=start,
        end=end,
        detector_version=rows[0].detector_version if rows else None,
        anomalies=[_anomaly(row) for row in rows[:limit]],
        truncated=len(rows) > limit,
    )


def export_csv(
    session: Session,
    actor: User,
    filters: dict[str, Any],
    sort: str,
    descending: bool,
    client: ClientInfo,
) -> tuple[str, int]:
    items, _ = repository.list_equipment(session, filters, sort, descending, 0, EXPORT_LIMIT)
    content = to_csv(EXPORT_COLUMNS, (to_out(item).model_dump() for item in items))
    audit.record(
        session,
        "EXPORT",
        user_id=actor.id,
        entity_type="equipment",
        ip_address=client.ip_address,
        user_agent=client.user_agent,
        changes={
            "filters": {k: v for k, v in filters.items() if v is not None},
            "rows": len(items),
        },
    )
    session.commit()
    return content, len(items)
