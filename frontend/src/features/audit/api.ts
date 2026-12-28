import { useQuery } from "@tanstack/react-query";

import { apiRequest } from "../../lib/api.ts";
import type { Page } from "../../types/api.ts";

export const PAGE_SIZE = 50;

export type AuditEntry = {
  id: number;
  occurred_at: string;
  action: string;
  user_email: string | null;
  user_name: string | null;
  entity_type: string | null;
  entity_id: number | null;
  entity_label: string | null;
  ip_address: string | null;
  user_agent: string | null;
  changes: Record<string, unknown> | null;
};

export function useAuditEntries(query: string) {
  return useQuery({
    queryKey: ["audit", "list", query],
    queryFn: ({ signal }) => apiRequest<Page<AuditEntry>>(`/audit?${query}`, { signal }),
    placeholderData: (previous) => previous,
  });
}

export function useAuditFacets() {
  return useQuery({
    queryKey: ["audit", "facets"],
    queryFn: ({ signal }) =>
      apiRequest<{ actions: string[]; entity_types: string[] }>("/audit/facets", { signal }),
    staleTime: 60_000,
  });
}
