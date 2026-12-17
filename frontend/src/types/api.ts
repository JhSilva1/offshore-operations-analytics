// Response shapes returned by the backend API.
// Kept in sync by hand for now; generated from OpenAPI in a later phase.

export type HealthResponse = {
  status: "ok" | "degraded";
  database: "ok" | "unavailable";
};

/** GET /auth/me */
export type User = {
  id: number;
  email: string;
  full_name: string;
  role: string;
  permissions: string[];
};

/** POST /auth/login */
export type LoginResponse = {
  user: User;
  expires_at: string;
};

// Dashboard (GET /dashboard/...). Decimals arrive as strings so no digit is lost.

export type Period = { start: string; end: string };

export type KpiCard = {
  key: string;
  label: string;
  unit: string;
  better: "higher" | "lower" | "closer_to_zero";
  value: string | null;
  restricted: boolean;
  details: Record<string, string | number | null>;
};

export type DashboardKpis = {
  notice: string;
  period: Period;
  vessel_code: string | null;
  budget_months_complete: boolean;
  cards: KpiCard[];
  overdue_orders: number;
};

export type MonthlyPoint = {
  month: string;
  end: string;
  fleet_utilization_pct: string | null;
  fuel_consumed_m3: string;
  co2_estimated_t: string;
  total_operating_cost_usd: string | null;
  actual_usd: string | null;
  budget_usd: string | null;
};

export type MonthlyTrend = {
  notice: string;
  period: Period;
  vessel_code: string | null;
  costs_restricted: boolean;
  months: MonthlyPoint[];
};

export type VesselRow = {
  vessel_code: string;
  vessel_name: string;
  vessel_type: string;
  status: string;
  fleet_utilization_pct: string | null;
  fuel_consumed_m3: string;
  fuel_m3_per_operating_hour: string | null;
  total_operating_cost_usd: string | null;
  budget_variance_pct: string | null;
};

export type VesselComparison = {
  notice: string;
  period: Period;
  costs_restricted: boolean;
  vessels: VesselRow[];
};

/** Every list endpoint answers with this envelope (docs/api-conventions.md). */
export type Page<T> = {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
};
