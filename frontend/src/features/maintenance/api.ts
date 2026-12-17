import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiRequest } from "../../lib/api.ts";
import { toQuery } from "../../lib/useListParams.ts";
import type { Page } from "../../types/api.ts";
import type { Equipment } from "../equipment/model.ts";
import type { Order, OrderDetail, Reliability } from "./model.ts";

export const PAGE_SIZE = 25;

export function useOrders(query: string) {
  return useQuery({
    queryKey: ["maintenance", "orders", query],
    queryFn: ({ signal }) => apiRequest<Page<Order>>(`/maintenance/orders?${query}`, { signal }),
    placeholderData: (previous) => previous,
  });
}

export function useOrder(code: string) {
  return useQuery({
    queryKey: ["maintenance", "order", code],
    queryFn: ({ signal }) =>
      apiRequest<OrderDetail>(`/maintenance/orders/${encodeURIComponent(code)}`, { signal }),
  });
}

/** POST a new order (code null) or PATCH an existing one. */
export function useSaveOrder(code: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: Record<string, unknown>) =>
      code
        ? apiRequest<OrderDetail>(`/maintenance/orders/${encodeURIComponent(code)}`, {
            method: "PATCH",
            body,
          })
        : apiRequest<OrderDetail>("/maintenance/orders", { method: "POST", body }),
    onSuccess: (saved) => {
      queryClient.setQueryData(["maintenance", "order", saved.code], saved);
      // Lists, counts and KPIs that depend on orders.
      for (const key of ["maintenance", "equipment", "vessels", "dashboard"]) {
        void queryClient.invalidateQueries({ queryKey: [key] });
      }
    },
  });
}

export function useReliability(
  params: { start: string; end: string; vessel: string | null },
  enabled: boolean,
) {
  return useQuery({
    queryKey: ["maintenance", "reliability", params],
    queryFn: ({ signal }) =>
      apiRequest<Reliability>(
        `/maintenance/reliability?${toQuery({
          start: params.start,
          end: params.end,
          vessel_code: params.vessel,
          limit: 50,
        })}`,
        { signal },
      ),
    enabled,
  });
}

/** Every equipment item, to choose from when opening an order (150 in the simulated fleet). */
export function useEquipmentOptions() {
  return useQuery({
    queryKey: ["equipment", "options"],
    queryFn: ({ signal }) =>
      apiRequest<Page<Equipment>>(`/equipment?${toQuery({ page_size: 200, sort: "code" })}`, {
        signal,
      }),
    staleTime: 5 * 60_000,
  });
}
