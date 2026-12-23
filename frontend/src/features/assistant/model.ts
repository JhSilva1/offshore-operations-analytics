// Types of the assistant endpoints (backend/app/modules/assistant/schemas.py).

export type Citation = {
  tool: string;
  source: string;
  period_start?: string | null;
  /** Exclusive. */
  period_end?: string | null;
  as_of?: string | null;
  subject?: string | null;
};

export type ToolUse = {
  name: string;
  arguments: Record<string, unknown>;
  ok: boolean;
  refused: string | null;
};

export type AssistantAnswer = {
  notice: string;
  answer: string;
  citations: Citation[];
  tools: ToolUse[];
  refused: boolean;
  refusal_code: string | null;
  fallback: boolean;
  unsupported_numbers: string[];
  model: string | null;
  seconds: number;
};

export type ExecutiveSummary = {
  notice: string;
  summary: string;
  source: "model" | "template";
  reason: string | null;
  unsupported_numbers: string[];
  citation: Citation;
  model: string | null;
  seconds: number;
};

export type AssistantStatus = { enabled: boolean; model: string | null; tools: string[] };

/** One question of this visit and its answer (kept in memory only, never stored). */
export type Exchange = { id: number; question: string; answer: AssistantAnswer };

/** The sample questions of the phase 6 gate (ROADMAP). */
export const SAMPLE_QUESTIONS = [
  "What was fleet utilization in March 2026?",
  "Which vessel burned the most fuel from Dec 2025 to Nov 2026?",
  "Which vessels were over budget in Q3 2026?",
  "How many maintenance orders are overdue now, and on which equipment?",
  "What were fleet MTBF and MTTR in the default period?",
  "What anomalies did SIM-PSV-01-ME2 have in the last 30 days?",
  "Compare operating cost of SIM-PSV-02 and SIM-PSV-03 in 2026.",
];

export const TOOL_LABELS: Record<string, string> = {
  get_kpis: "Dashboard KPIs",
  fuel_by_vessel: "Fuel by vessel",
  cost_vs_budget: "Cost against budget",
  overdue_orders: "Overdue maintenance orders",
  equipment_anomalies: "Equipment anomaly flags",
  list_vessels: "Vessel list",
};

export const REFUSAL_TEXT: Record<string, string> = {
  unknown_tool: "not a tool the assistant has",
  forbidden: "your role cannot see this",
  invalid_arguments: "invalid arguments",
  not_found: "not found",
  read_only_violation: "tried to change data, stopped",
};
