import { useQuery } from "@tanstack/react-query";

import { apiRequest } from "../../lib/api.ts";
import { toQuery } from "../../lib/useListParams.ts";
import type { Page } from "../../types/api.ts";
import type { Vessel } from "../fleet/model.ts";
import type { AnomalySeries, Equipment, EquipmentDetail, ReadingSeries } from "./model.ts";

export const PAGE_SIZE = 25;

export function useEquipmentList(query: string) {
  return useQuery({
    queryKey: ["equipment", "list", query],
    queryFn: ({ signal }) => apiRequest<Page<Equipment>>(`/equipment?${query}`, { signal }),
    placeholderData: (previous) => previous,
  });
}

export function useEquipment(code: string) {
  return useQuery({
    queryKey: ["equipment", "detail", code],
    queryFn: ({ signal }) =>
      apiRequest<EquipmentDetail>(`/equipment/${encodeURIComponent(code)}`, {
        signal,
      }),
  });
}

export function useReadings(code: string, bounds: { start: string; end: string } | null) {
  return useQuery({
    queryKey: ["equipment", "readings", code, bounds],
    queryFn: ({ signal }) =>
      apiRequest<ReadingSeries>(
        `/equipment/${encodeURIComponent(code)}/readings?${toQuery({ ...bounds, limit: 5000 })}`,
        { signal },
      ),
    enabled: bounds !== null,
  });
}

/** Readings flagged by the anomaly detection, for the same window as the readings. */
export function useAnomalies(code: string, bounds: { start: string; end: string } | null) {
  return useQuery({
    queryKey: ["equipment", "anomalies", code, bounds],
    queryFn: ({ signal }) =>
      apiRequest<AnomalySeries>(
        `/equipment/${encodeURIComponent(code)}/anomalies?${toQuery({ ...bounds, limit: 5000 })}`,
        { signal },
      ),
    enabled: bounds !== null,
  });
}

/** Every vessel, for the vessel filter (24 in the simulated fleet; the API allows 200 a page). */
export function useVesselOptions() {
  return useQuery({
    queryKey: ["vessels", "options"],
    queryFn: ({ signal }) =>
      apiRequest<Page<Vessel>>(`/vessels?${toQuery({ page_size: 200, sort: "code" })}`, { signal }),
    staleTime: 5 * 60_000,
  });
}
