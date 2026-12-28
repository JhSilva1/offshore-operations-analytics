// Alerts as the API sends them (backend/app/modules/alerts/schemas.py). Raised by the rules in
// docs/alerts.md; people only acknowledge and resolve them.

import type { Tone } from "../../components/ui/StatusBadge.tsx";

export const RULES = {
  EQUIPMENT_ANOMALY: "Sensor anomaly",
  MAINTENANCE_OVERDUE: "Overdue maintenance",
  BUDGET_OVERRUN: "Over budget",
  EQUIPMENT_FAILED: "Equipment failed",
} as const;
export type RuleCode = keyof typeof RULES;

export type Severity = "critical" | "warning" | "info";
export const SEVERITIES: Record<Severity, { label: string; tone: Tone }> = {
  critical: { label: "Critical", tone: "critical" },
  warning: { label: "Warning", tone: "warn" },
  info: { label: "Info", tone: "neutral" },
};

export type AlertState = "open" | "acknowledged" | "resolved";

/** The state filter of the list; "unresolved" is open plus acknowledged. */
export const STATE_FILTERS = [
  ["unresolved", "Not resolved"],
  ["open", "Waiting"],
  ["acknowledged", "Acknowledged"],
  ["resolved", "Resolved"],
  ["all", "All"],
] as const;

export type Alert = {
  id: number;
  rule_code: RuleCode;
  severity: Severity;
  state: AlertState;
  title: string;
  message: string;
  vessel_code: string | null;
  equipment_code: string | null;
  order_code: string | null;
  triggered_at: string;
  acknowledged_at: string | null;
  acknowledged_by: string | null;
  resolved_at: string | null;
  resolved_by: string | null;
  resolution_note: string | null;
  context: Record<string, unknown>;
  costs_restricted: boolean;
};

export type AlertSummary = {
  open: number;
  acknowledged: number;
  by_severity: Record<Severity, number>;
};
