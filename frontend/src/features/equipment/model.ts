// Equipment types and labels, as the API sends them (backend/app/modules/equipment/schemas.py).
// Normal ranges are SIMULATED per equipment type: invented for this project, not manufacturer data.

import type { Tone } from "../../components/ui/StatusBadge.tsx";

export const EQUIPMENT_TYPES = {
  MAIN_ENGINE: "Main engine",
  GENERATOR: "Diesel generator",
  PUMP: "Centrifugal pump",
  COMPRESSOR: "Air compressor",
  HYDRAULIC: "Hydraulic power unit",
  AUX: "Deck machinery",
} as const;

export type EquipmentStatus =
  "operational" | "degraded" | "failed" | "under_maintenance" | "decommissioned";

export const EQUIPMENT_STATUSES: Record<EquipmentStatus, { label: string; tone: Tone }> = {
  operational: { label: "Operational", tone: "ok" },
  degraded: { label: "Degraded", tone: "warn" },
  failed: { label: "Failed", tone: "critical" },
  under_maintenance: { label: "Under maintenance", tone: "neutral" },
  decommissioned: { label: "Decommissioned", tone: "muted" },
};

export type Criticality = "low" | "medium" | "high" | "critical";
export const CRITICALITIES: Record<Criticality, string> = {
  low: "Low",
  medium: "Medium",
  high: "High",
  critical: "Critical",
};

export type Equipment = {
  code: string;
  name: string;
  vessel_code: string;
  equipment_type: keyof typeof EQUIPMENT_TYPES;
  manufacturer: string;
  criticality: Criticality;
  status: EquipmentStatus;
  operating_hours: string;
  installed_on: string;
  last_maintenance_at: string | null;
  next_maintenance_due_at: string | null;
};

export type NormalRanges = {
  temperature_min_c: string;
  temperature_max_c: string;
  pressure_min_bar: string;
  pressure_max_bar: string;
  vibration_max_mm_s: string;
  maintenance_interval_hours: number;
};

export type Reading = {
  recorded_at: string;
  temperature_c: string;
  pressure_bar: string;
  vibration_mm_s: string;
  operating_hours: string;
};

export type Flag = "ok" | "low" | "high";
export type Measure = "temperature" | "pressure" | "vibration";

export type EquipmentDetail = Equipment & {
  vessel_name: string;
  equipment_type_name: string;
  normal_ranges: NormalRanges;
  latest_reading: (Reading & { flags: Record<Measure, Flag> }) | null;
  health: "normal" | "warning" | "no_data";
  open_maintenance_orders: number;
  anomalies_last_30_days: number;
};

export type ReadingSeries = {
  equipment_code: string;
  start: string;
  end: string;
  normal_ranges: NormalRanges;
  readings: Reading[];
  truncated: boolean;
};

/** A reading flagged by the statistical anomaly detection (pipelines, docs/anomaly-detection.md). */
export type Anomaly = {
  recorded_at: string;
  kind: "spike" | "drift";
  sensor: Measure;
  value: string;
  baseline: string;
  score: string;
};

export type AnomalySeries = {
  equipment_code: string;
  start: string;
  end: string;
  detector_version: string | null;
  anomalies: Anomaly[];
  truncated: boolean;
};

export const ANOMALY_KINDS: Record<Anomaly["kind"], string> = {
  spike: "Spike",
  drift: "Drift",
};

/** The three measures: where each value is, its unit and its simulated range. */
export const MEASURES: {
  key: Measure;
  label: string;
  unit: string;
  value: (reading: Reading) => string;
  range: (ranges: NormalRanges) => { min: string | null; max: string };
}[] = [
  {
    key: "temperature",
    label: "Temperature",
    unit: "°C",
    value: (reading) => reading.temperature_c,
    range: (r) => ({ min: r.temperature_min_c, max: r.temperature_max_c }),
  },
  {
    key: "pressure",
    label: "Pressure",
    unit: "bar",
    value: (reading) => reading.pressure_bar,
    range: (r) => ({ min: r.pressure_min_bar, max: r.pressure_max_bar }),
  },
  {
    key: "vibration",
    label: "Vibration",
    unit: "mm/s",
    value: (reading) => reading.vibration_mm_s,
    range: (r) => ({ min: null, max: r.vibration_max_mm_s }), // only an upper limit
  },
];

/** "ok" | "low" | "high" against a range, the same rule as app/domain/equipment.py. */
export function flagOf(value: string, range: { min: string | null; max: string }): Flag {
  const number = Number(value);
  if (range.min !== null && number < Number(range.min)) return "low";
  if (number > Number(range.max)) return "high";
  return "ok";
}

export function rangeText(range: { min: string | null; max: string }, unit: string): string {
  return range.min === null ? `up to ${range.max} ${unit}` : `${range.min}–${range.max} ${unit}`;
}

export const FLAG_TEXT: Record<Flag, string> = {
  ok: "In range",
  low: "Below range",
  high: "Above range",
};

/** Reading windows offered on the detail page, counted back from the latest reading. */
export const WINDOWS = [
  { days: 7, label: "7 days" },
  { days: 30, label: "30 days" },
  { days: 90, label: "90 days" },
  { days: 365, label: "1 year" },
];

/** start and end (exclusive) of a window that ends just after the latest reading. */
export function windowBounds(latest: string, days: number): { start: string; end: string } {
  const end = new Date(new Date(latest).getTime() + 1000);
  const start = new Date(end.getTime() - days * 86_400_000);
  return { start: start.toISOString(), end: end.toISOString() };
}
