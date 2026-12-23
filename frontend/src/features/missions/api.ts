import { useQuery } from "@tanstack/react-query";

import { apiRequest } from "../../lib/api.ts";
import { toQuery } from "../../lib/useListParams.ts";
import type { Page } from "../../types/api.ts";
import type { Mission, MissionDetail, Performance, Timeline } from "./model.ts";

export const PAGE_SIZE = 25;

export function useMissions(query: string) {
  return useQuery({
    queryKey: ["missions", "list", query],
    queryFn: ({ signal }) => apiRequest<Page<Mission>>(`/missions?${query}`, { signal }),
    placeholderData: (previous) => previous,
  });
}

export function useMission(code: string) {
  return useQuery({
    queryKey: ["missions", "detail", code],
    queryFn: ({ signal }) =>
      apiRequest<MissionDetail>(`/missions/${encodeURIComponent(code)}`, { signal }),
  });
}

export function useMissionPerformance(
  params: { start: string; end: string; vessel: string | null },
  enabled: boolean,
) {
  return useQuery({
    queryKey: ["missions", "performance", params],
    queryFn: ({ signal }) =>
      apiRequest<Performance>(
        `/missions/performance?${toQuery({
          start: params.start,
          end: params.end,
          vessel_code: params.vessel,
        })}`,
        { signal },
      ),
    enabled,
  });
}

export function useTimeline(params: {
  start: string | null;
  vessel: string | null;
  type: string | null;
}) {
  return useQuery({
    queryKey: ["missions", "timeline", params],
    queryFn: ({ signal }) =>
      apiRequest<Timeline>(
        `/missions/timeline?${toQuery({
          start: params.start,
          vessel_code: params.vessel,
          mission_type: params.type,
        })}`,
        { signal },
      ),
    placeholderData: (previous) => previous,
  });
}
