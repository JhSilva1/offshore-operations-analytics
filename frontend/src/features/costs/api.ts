import { useQuery } from "@tanstack/react-query";

import { apiRequest } from "../../lib/api.ts";
import { toQuery } from "../../lib/useListParams.ts";
import type { Page } from "../../types/api.ts";
import type { CostLine, CostMonthly, CostSummary } from "./model.ts";

export const PAGE_SIZE = 25;

type Scope = { start: string; end: string; vessel: string | null };
const scope = ({ start, end, vessel }: Scope) => toQuery({ start, end, vessel_code: vessel });

export function useCostSummary(params: Scope, enabled: boolean) {
  return useQuery({
    queryKey: ["costs", "summary", params],
    queryFn: ({ signal }) => apiRequest<CostSummary>(`/costs/summary?${scope(params)}`, { signal }),
    enabled,
  });
}

export function useCostMonthly(params: Scope, enabled: boolean) {
  return useQuery({
    queryKey: ["costs", "monthly", params],
    queryFn: ({ signal }) => apiRequest<CostMonthly>(`/costs/monthly?${scope(params)}`, { signal }),
    enabled,
  });
}

export function useCostLines(query: string) {
  return useQuery({
    queryKey: ["costs", "lines", query],
    queryFn: ({ signal }) => apiRequest<Page<CostLine>>(`/costs/lines?${query}`, { signal }),
    placeholderData: (previous) => previous,
  });
}
