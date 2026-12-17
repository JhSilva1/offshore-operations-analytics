import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiRequest } from "../../lib/api.ts";
import type { Page } from "../../types/api.ts";
import type { Vessel, VesselDetail } from "./model.ts";

export const PAGE_SIZE = 25;

export function useVessels(query: string) {
  return useQuery({
    queryKey: ["vessels", "list", query],
    queryFn: ({ signal }) => apiRequest<Page<Vessel>>(`/vessels?${query}`, { signal }),
    placeholderData: (previous) => previous, // keep the old page on screen while the next loads
  });
}

export function useVessel(code: string) {
  return useQuery({
    queryKey: ["vessels", "detail", code],
    queryFn: ({ signal }) =>
      apiRequest<VesselDetail>(`/vessels/${encodeURIComponent(code)}`, { signal }),
  });
}

export function useSaveVessel(code: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: Record<string, unknown>) =>
      code
        ? apiRequest<VesselDetail>(`/vessels/${encodeURIComponent(code)}`, {
            method: "PATCH",
            body,
          })
        : apiRequest<VesselDetail>("/vessels", { method: "POST", body }),
    onSuccess: (saved) => {
      queryClient.setQueryData(["vessels", "detail", saved.code], saved);
      void queryClient.invalidateQueries({ queryKey: ["vessels", "list"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });
}
