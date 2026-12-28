import { useQuery } from "@tanstack/react-query";

import { apiRequest } from "../../lib/api.ts";
import { toQuery } from "../../lib/useListParams.ts";
import type { Page } from "../../types/api.ts";
import type { HseEvent, HseSummary } from "./model.ts";

export const PAGE_SIZE = 25;

export function useHseSummary(
  params: { start: string; end: string; vessel: string | null },
  enabled: boolean,
) {
  return useQuery({
    queryKey: ["hse", "summary", params],
    queryFn: ({ signal }) =>
      apiRequest<HseSummary>(
        `/hse/summary?${toQuery({ start: params.start, end: params.end, vessel_code: params.vessel })}`,
        { signal },
      ),
    enabled,
  });
}

export function useHseEvents(query: string) {
  return useQuery({
    queryKey: ["hse", "events", query],
    queryFn: ({ signal }) => apiRequest<Page<HseEvent>>(`/hse/events?${query}`, { signal }),
    placeholderData: (previous) => previous,
  });
}
