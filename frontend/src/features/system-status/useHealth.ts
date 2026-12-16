import { useQuery } from "@tanstack/react-query";

import { fetchHealth } from "../../lib/api.ts";

export const HEALTH_REFRESH_MS = 15_000;

/** Polls the backend health endpoint. TanStack Query handles caching, retries and loading state. */
export function useHealth() {
  return useQuery({
    queryKey: ["health"],
    queryFn: ({ signal }) => fetchHealth(signal),
    refetchInterval: HEALTH_REFRESH_MS,
  });
}
