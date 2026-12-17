import { useQuery } from "@tanstack/react-query";

import { apiRequest } from "../../lib/api.ts";
import { toQuery } from "../../lib/useListParams.ts";
import type { Page } from "../../types/api.ts";
import type { FuelDaily, FuelMonthly, FuelRecord, FuelSummary } from "./model.ts";

export const PAGE_SIZE = 25;

type Scope = { start: string; end: string; vessel: string | null };
const scope = ({ start, end, vessel }: Scope) => toQuery({ start, end, vessel_code: vessel });

export function useFuelSummary(params: Scope, enabled: boolean) {
  return useQuery({
    queryKey: ["fuel", "summary", params],
    queryFn: ({ signal }) => apiRequest<FuelSummary>(`/fuel/summary?${scope(params)}`, { signal }),
    enabled,
  });
}

/** Daily values when the period has at most 366 days, otherwise monthly. */
export function useFuelTrend(params: Scope, daily: boolean, enabled: boolean) {
  return useQuery<FuelDaily | FuelMonthly>({
    queryKey: ["fuel", daily ? "daily" : "monthly", params],
    queryFn: ({ signal }) =>
      daily
        ? apiRequest<FuelDaily>(`/fuel/daily?${scope(params)}`, { signal })
        : apiRequest<FuelMonthly>(`/fuel/monthly?${scope(params)}`, { signal }),
    enabled,
  });
}

export function useFuelRecords(query: string, enabled: boolean) {
  return useQuery({
    queryKey: ["fuel", "records", query],
    queryFn: ({ signal }) => apiRequest<Page<FuelRecord>>(`/fuel/records?${query}`, { signal }),
    placeholderData: (previous) => previous,
    enabled,
  });
}
