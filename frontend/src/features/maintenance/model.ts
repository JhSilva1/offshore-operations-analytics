// Maintenance order types, labels and rules as the API has them (backend/app/modules/maintenance/
// schemas.py and app/domain/maintenance.py). The API checks every rule again.

import type { Tone } from "../../components/ui/StatusBadge.tsx";

export const MAINTENANCE_TYPES = {
  PREVENTIVE: "Preventive",
  CORRECTIVE: "Corrective",
  PREDICTIVE: "Predictive",
  INSPECTION: "Inspection",
} as const;
export type MaintenanceType = keyof typeof MAINTENANCE_TYPES;

export type Priority = "low" | "medium" | "high" | "critical";
export const PRIORITIES: Record<Priority, string> = {
  low: "Low",
  medium: "Medium",
  high: "High",
  critical: "Critical",
};

export type OrderStatus = "open" | "scheduled" | "in_progress" | "completed" | "cancelled";
export const ORDER_STATUSES: Record<OrderStatus, { label: string; tone: Tone }> = {
  open: { label: "Open", tone: "neutral" },
  scheduled: { label: "Scheduled", tone: "neutral" },
  in_progress: { label: "In progress", tone: "warn" },
  completed: { label: "Completed", tone: "ok" },
  cancelled: { label: "Cancelled", tone: "muted" },
};

/** Where an order may go from each status: the same table as TRANSITIONS in the backend. */
export const TRANSITIONS: Record<OrderStatus, OrderStatus[]> = {
  open: ["scheduled", "in_progress", "cancelled"],
  scheduled: ["open", "in_progress", "cancelled"],
  in_progress: ["completed", "cancelled"],
  completed: [],
  cancelled: [],
};

/** The button that moves an order to each status. */
export const ACTIONS: Record<OrderStatus, string> = {
  open: "Back to open",
  scheduled: "Schedule",
  in_progress: "Start work",
  completed: "Complete",
  cancelled: "Cancel order",
};

export type Order = {
  code: string;
  equipment_code: string;
  vessel_code: string;
  maintenance_type: MaintenanceType;
  priority: Priority;
  status: OrderStatus;
  title: string;
  failure_mode: string | null;
  opened_at: string;
  due_date: string | null;
  started_at: string | null;
  completed_at: string | null;
  downtime_hours: string | null;
  labor_cost: string | null;
  parts_cost: string | null;
  overdue: boolean;
  days_overdue: number;
};

export type OrderDetail = Order & {
  description: string | null;
  equipment_name: string;
  equipment_criticality: string;
  vessel_name: string;
  costs_restricted: boolean;
};

export type Reliability = {
  period_start: string;
  period_end: string;
  vessel_code: string | null;
  fleet: {
    run_hours: string;
    failures: number;
    mtbf_h: string | null;
    repairs: number;
    mttr_h: string | null;
  };
  equipment: {
    equipment_code: string;
    equipment_name: string;
    vessel_code: string;
    equipment_type: string;
    run_hours: string;
    failures: number;
    mtbf_h: string | null;
    repairs: number;
    mttr_h: string | null;
  }[];
};

/** The form keeps text; `toBody` turns it into the API's JSON. */
export type OrderForm = {
  equipment_code: string;
  maintenance_type: MaintenanceType;
  priority: Priority;
  title: string;
  description: string;
  failure_mode: string;
  due_date: string;
};

export function emptyForm(equipmentCode = ""): OrderForm {
  return {
    equipment_code: equipmentCode,
    maintenance_type: "CORRECTIVE",
    priority: "medium",
    title: "",
    description: "",
    failure_mode: "",
    due_date: "",
  };
}

export function toForm(order: OrderDetail): OrderForm {
  return {
    equipment_code: order.equipment_code,
    maintenance_type: order.maintenance_type,
    priority: order.priority,
    title: order.title,
    description: order.description ?? "",
    failure_mode: order.failure_mode ?? "",
    due_date: order.due_date ?? "",
  };
}

/** Today in UTC as YYYY-MM-DD: the API compares due dates with the UTC day. */
export function todayUtc(now = new Date()): string {
  return now.toISOString().slice(0, 10);
}

export function validate(
  form: OrderForm,
  creating: boolean,
  today: string,
): Partial<Record<keyof OrderForm, string>> {
  const errors: Partial<Record<keyof OrderForm, string>> = {};
  if (creating && !form.equipment_code.trim()) errors.equipment_code = "Choose the equipment.";
  const title = form.title.trim();
  if (title.length < 3 || title.length > 200) errors.title = "From 3 to 200 characters.";
  if (form.description.length > 4000) errors.description = "At most 4,000 characters.";
  const failure = form.failure_mode.trim();
  if (form.maintenance_type === "CORRECTIVE" && !failure) {
    errors.failure_mode = "A corrective order says what failed.";
  }
  if (failure.length > 100) errors.failure_mode = "At most 100 characters.";
  if (creating && form.due_date && form.due_date < today) {
    errors.due_date = "The due date cannot be in the past.";
  }
  return errors;
}

/** POST body (every field), or PATCH body (only what changed; the equipment and type stay). */
export function toBody(form: OrderForm, original?: OrderForm): Record<string, unknown> {
  const body: Record<string, unknown> = {
    equipment_code: form.equipment_code.trim(),
    maintenance_type: form.maintenance_type,
    priority: form.priority,
    title: form.title.trim(),
    description: form.description.trim() || null,
    failure_mode: form.maintenance_type === "CORRECTIVE" ? form.failure_mode.trim() || null : null,
    due_date: form.due_date || null,
  };
  if (!original) return body;
  const before = toBody(original);
  delete body.equipment_code;
  delete body.maintenance_type;
  for (const key of Object.keys(body)) {
    if (body[key] === before[key]) delete body[key];
  }
  return body;
}
