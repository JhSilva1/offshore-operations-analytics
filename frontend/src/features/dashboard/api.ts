import { useQuery } from "@tanstack/react-query";

import { apiRequest } from "../../lib/api.ts";
import type { DashboardKpis, MonthlyTrend, VesselComparison } from "../../types/api.ts";

export type DashboardQuery = { start: string; end: string; vessel: string | null };

function query(params: DashboardQuery, withVessel = true): string {
  const search = new URLSearchParams({ start: params.start, end: params.end });
  if (withVessel && params.vessel) search.set("vessel_code", params.vessel);
  return search.toString();
}

export function useKpis(params: DashboardQuery, enabled: boolean) {
  return useQuery({
    queryKey: ["dashboard", "kpis", params],
    queryFn: ({ signal }) =>
      apiRequest<DashboardKpis>(`/dashboard/kpis?${query(params)}`, { signal }),
    enabled,
  });
}

export function useMonthly(params: DashboardQuery, enabled: boolean) {
  return useQuery({
    queryKey: ["dashboard", "monthly", params],
    queryFn: ({ signal }) =>
      apiRequest<MonthlyTrend>(`/dashboard/monthly?${query(params)}`, { signal }),
    enabled,
  });
}

/** One row per vessel; the vessel filter does not apply (it is the list to choose from). */
export function useVesselComparison(params: DashboardQuery, enabled: boolean) {
  const fleet = { ...params, vessel: null };
  return useQuery({
    queryKey: ["dashboard", "vessels", fleet],
    queryFn: ({ signal }) =>
      apiRequest<VesselComparison>(`/dashboard/vessels?${query(fleet, false)}`, { signal }),
    enabled,
  });
}
