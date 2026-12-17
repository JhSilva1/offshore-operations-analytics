// Cost responses as the API sends them (backend/app/modules/costs/schemas.py). Amounts are USD
// strings equal to the reference SQL; the page only formats them.

export const COST_CATEGORIES = {
  FUEL: "Fuel",
  MAINTENANCE: "Maintenance",
  CREW: "Crew",
  LOGISTICS: "Logistics",
  EQUIPMENT: "Equipment",
  SERVICES: "Third-party services",
  OPERATIONS: "General operations",
} as const;
export type CostCategory = keyof typeof COST_CATEGORIES;

export type CostSummary = {
  period: { start: string; end: string };
  vessel_code: string | null;
  total_operating_cost_usd: string;
  by_category: {
    category_code: CostCategory;
    category_name: string;
    amount_usd: string;
    share_pct: string | null;
  }[];
  by_vessel: {
    vessel_code: string | null;
    vessel_name: string | null;
    amount_usd: string;
    share_pct: string | null;
  }[];
  by_cost_center: { cost_center: string; amount_usd: string; share_pct: string | null }[];
};

export type BudgetFigures = {
  actual_usd: string;
  budget_usd: string;
  budget_variance_pct: string | null;
};

export type CostMonthly = {
  budget_months_complete: boolean;
  period_total: BudgetFigures;
  months: (BudgetFigures & { month: string; end: string; total_operating_cost_usd: string })[];
};

export type CostLine = {
  incurred_on: string;
  vessel_code: string | null;
  category_code: CostCategory;
  cost_center: string;
  amount: string;
  currency: string;
  description: string | null;
  source: "generated" | "manual";
  maintenance_order_code: string | null;
  from_fuel_record: boolean;
};
