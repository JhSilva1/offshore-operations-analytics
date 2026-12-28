import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiRequest } from "../../lib/api.ts";
import type { Page } from "../../types/api.ts";
import type { Alert, AlertSummary } from "./model.ts";

export const PAGE_SIZE = 25;

export function useAlerts(query: string) {
  return useQuery({
    queryKey: ["alerts", "list", query],
    queryFn: ({ signal }) => apiRequest<Page<Alert>>(`/alerts?${query}`, { signal }),
    placeholderData: (previous) => previous,
  });
}

/** For the menu badge: refreshed every minute while the app is open. */
export function useAlertSummary(enabled: boolean) {
  return useQuery({
    queryKey: ["alerts", "summary"],
    queryFn: ({ signal }) => apiRequest<AlertSummary>("/alerts/summary", { signal }),
    enabled,
    refetchInterval: 60_000,
  });
}

export function useAlertAction() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      id,
      action,
      note,
    }: {
      id: number;
      action: "acknowledge" | "resolve";
      note?: string;
    }) =>
      apiRequest<Alert>(`/alerts/${id}/${action}`, {
        method: "POST",
        body: action === "resolve" ? { note: note || null } : undefined,
      }),
    onSettled: () => void queryClient.invalidateQueries({ queryKey: ["alerts"] }),
  });
}
