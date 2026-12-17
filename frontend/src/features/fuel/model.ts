// Fuel responses as the API sends them (backend/app/modules/fuel/schemas.py). Every figure comes
// from the KPI reference queries; the page only formats it.

export type OperatingMode = "transit" | "dp_operation" | "standby" | "port";

export const OPERATING_MODES: Record<OperatingMode, string> = {
  transit: "Transit",
  dp_operation: "Dynamic positioning (DP)",
  standby: "Standby",
  port: "In port",
};

export type FuelTotals = {
  fuel_consumed_m3: string;
  operating_hours: string;
  fuel_m3_per_operating_hour: string | null;
  co2_estimated_t: string;
};

export type FuelSummary = {
  period: { start: string; end: string };
  vessel_code: string | null;
  totals: FuelTotals;
  by_mode: {
    operating_mode: OperatingMode;
    fuel_consumed_m3: string;
    operating_hours: string;
    fuel_m3_per_hour: string | null;
    share_pct: string | null;
  }[];
};

export type FuelDaily = { days: (FuelTotals & { day: string })[] };
export type FuelMonthly = { months: (FuelTotals & { month: string; end: string })[] };

export type FuelRecord = {
  vessel_code: string;
  record_date: string;
  operating_mode: OperatingMode;
  operating_hours: string;
  fuel_type: string;
  fuel_consumed_m3: string;
  distance_nm: string | null;
  mission_code: string | null;
  fuel_price_usd_per_m3: string | null;
  fuel_cost_usd: string | null;
};

/** The API gives daily values for at most 366 days; longer periods are shown month by month. */
export const MAX_DAILY_DAYS = 366;

export function periodDays(start: string, end: string): number {
  return Math.round(
    (Date.parse(`${end}T00:00:00Z`) - Date.parse(`${start}T00:00:00Z`)) / 86_400_000,
  );
}
