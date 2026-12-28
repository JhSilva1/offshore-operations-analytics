// HSE as the API sends it (backend/app/modules/hse/schemas.py). Simulated data: rates are
// computed by the reference queries and shown as they come; they are no benchmark.

import type { Tone } from "../../components/ui/StatusBadge.tsx";

export const EVENT_TYPES = {
  observation: "Observation",
  near_miss: "Near miss",
  first_aid: "First aid",
  medical_treatment: "Medical treatment",
  lost_time_injury: "Lost-time injury",
  property_damage: "Property damage",
  environmental: "Environmental",
} as const;
export type EventType = keyof typeof EVENT_TYPES;

export const SEVERITIES: Record<"low" | "medium" | "high", { label: string; tone: Tone }> = {
  low: { label: "Low", tone: "neutral" },
  medium: { label: "Medium", tone: "warn" },
  high: { label: "High", tone: "critical" },
};

export type HseRates = {
  worked_hours: string;
  events: number;
  observations: number;
  near_misses: number;
  first_aid: number;
  medical_treatment: number;
  lost_time_injuries: number;
  property_damage: number;
  environmental: number;
  recordable_injuries: number;
  lost_days: number;
  trir: string | null;
  ltir: string | null;
  near_miss_rate: string | null;
};

export type HseMonth = {
  month: string;
  worked_hours: string;
  events: number;
  observations: number;
  near_misses: number;
  first_aid: number;
  recordable_injuries: number;
  lost_time_injuries: number;
  damage_and_environment: number;
  trir: string | null;
};

export type HseVessel = {
  vessel_code: string;
  vessel_name: string;
  worked_hours: string;
  events: number;
  near_misses: number;
  recordable_injuries: number;
  lost_time_injuries: number;
  lost_days: number;
  trir: string | null;
  events_rate: string | null;
};

export type HseSummary = {
  period_start: string;
  period_end: string;
  vessel_code: string | null;
  rates: HseRates;
  months: HseMonth[];
  vessels: HseVessel[];
  last_lost_time_injury_at: string | null;
  days_since_lost_time_injury: number | null;
  open_investigations: number;
};

export type HseEvent = {
  code: string;
  vessel_code: string;
  mission_code: string | null;
  equipment_code: string | null;
  occurred_at: string;
  event_type: EventType;
  severity: "low" | "medium" | "high";
  title: string;
  description: string | null;
  lost_days: number | null;
  status: "open" | "closed";
  closed_at: string | null;
};
