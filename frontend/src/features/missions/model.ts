// Mission types, labels and the timeline geometry. Values come from the API as it sends them
// (backend/app/modules/missions/schemas.py); nothing here recomputes a KPI.

import type { Tone } from "../../components/ui/StatusBadge.tsx";

export const MISSION_TYPES = {
  SUPPLY: "Supply run",
  ANCHOR_HANDLING: "Anchor handling",
  ROV_SUPPORT: "ROV support",
  TOWING: "Towing",
  STANDBY_RESCUE: "Standby and rescue",
  CREW_TRANSFER: "Crew transfer",
} as const;
export type MissionType = keyof typeof MISSION_TYPES;

export type MissionStatus = "planned" | "in_progress" | "completed" | "cancelled";
export const MISSION_STATUSES: Record<MissionStatus, { label: string; tone: Tone }> = {
  planned: { label: "Planned", tone: "neutral" },
  in_progress: { label: "In progress", tone: "warn" },
  completed: { label: "Completed", tone: "ok" },
  cancelled: { label: "Cancelled", tone: "muted" },
};

export type Mission = {
  code: string;
  vessel_code: string;
  mission_type: MissionType;
  status: MissionStatus;
  origin: string;
  destination: string;
  planned_start: string;
  planned_end: string;
  actual_start: string | null;
  actual_end: string | null;
  late: boolean;
  delay_hours: string;
  estimated_cost_usd: string | null;
  actual_cost_usd: string | null;
  cost_variance_pct: string | null;
};

export type MissionDetail = Mission & {
  vessel_name: string;
  mission_type_name: string;
  fuel_consumed_m3: string;
  fuel_records: number;
  costs_restricted: boolean;
};

export type PerformanceRow = {
  missions_completed: number;
  completed_on_time: number;
  on_time_pct: string | null;
  avg_delay_hours: string | null;
  estimated_cost_usd: string | null;
  actual_cost_usd: string | null;
  cost_variance_pct: string | null;
};

export type Performance = {
  period_start: string;
  period_end: string;
  vessel_code: string | null;
  fleet: PerformanceRow;
  by_type: (PerformanceRow & { mission_type: MissionType; mission_type_name: string })[];
  status_counts: Record<MissionStatus, number>;
  costs_restricted: boolean;
};

export type TimelineBar = {
  code: string;
  mission_type: MissionType;
  status: MissionStatus;
  start: string;
  end: string;
  planned_start: string;
  planned_end: string;
  late: boolean;
};

export type Timeline = {
  start: string;
  end: string;
  now: string;
  lanes: { vessel_code: string; vessel_name: string; missions: TimelineBar[] }[];
};

/** "6.0" hours -> "6 h"; 30 -> "1.3 d" when a day or more, so long delays stay readable. */
export function formatDelay(hours: string): string {
  const value = Number(hours);
  if (value >= 24) return `${(value / 24).toFixed(1)} d`;
  return `${Number.isInteger(value) ? value : value.toFixed(1)} h`;
}

const DAY_MS = 86_400_000;
const ms = (iso: string) => new Date(iso.length === 10 ? `${iso}T00:00:00Z` : iso).getTime();

/** "2026-12-09" + 14 -> "2026-12-23" (UTC calendar days). */
export function addDays(isoDate: string, days: number): string {
  return new Date(ms(isoDate) + days * DAY_MS).toISOString().slice(0, 10);
}

/** Where a time span sits in the window, in percent of its width; null when it is outside.
 * Parts before or after the window are cut, so a bar never leaves its lane. */
export function spanPercent(
  start: string,
  end: string,
  windowStart: string,
  windowEnd: string,
): { left: number; width: number } | null {
  const from = ms(windowStart);
  const total = ms(windowEnd) - from;
  const left = Math.max(ms(start), from);
  const right = Math.min(ms(end), ms(windowEnd));
  if (right <= left) return null;
  return { left: ((left - from) / total) * 100, width: ((right - left) / total) * 100 };
}

/** Where one moment sits in the window, in percent; null when it is outside. */
export function pointPercent(at: string, windowStart: string, windowEnd: string): number | null {
  const from = ms(windowStart);
  const to = ms(windowEnd);
  const value = ms(at);
  if (value < from || value >= to) return null;
  return ((value - from) / (to - from)) * 100;
}

/** Day offsets of the grid lines: every 7 days from the window start. */
export function weekTicks(windowStart: string, windowEnd: string): string[] {
  const ticks: string[] = [];
  for (let day = windowStart; day < windowEnd; day = addDays(day, 7)) ticks.push(day);
  return ticks;
}
