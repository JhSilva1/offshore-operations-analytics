import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { ApiError, apiRequest } from "../../lib/api.ts";
import { SESSION_KEY } from "../../lib/queryClient.ts";
import type { LoginResponse, User } from "../../types/api.ts";

/** The signed-in user, or null when there is no valid session cookie. */
async function fetchSession(signal: AbortSignal): Promise<User | null> {
  try {
    return await apiRequest<User>("/auth/me", { signal });
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return null;
    throw error;
  }
}

export function useSession() {
  return useQuery({
    queryKey: SESSION_KEY,
    queryFn: ({ signal }) => fetchSession(signal),
    staleTime: 5 * 60_000,
  });
}

export function hasPermission(user: User | null | undefined, permission: string): boolean {
  return user?.permissions.includes(permission) ?? false;
}

export type Credentials = { email: string; password: string };

export function useLogin() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (credentials: Credentials) =>
      apiRequest<LoginResponse>("/auth/login", { method: "POST", body: credentials }),
    onSuccess: (response) => queryClient.setQueryData(SESSION_KEY, response.user),
  });
}

export function useLogout() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => apiRequest<void>("/auth/logout", { method: "POST" }),
    // Signed out locally even if the request fails (for example, the session already expired).
    onSettled: () => {
      queryClient.clear();
      queryClient.setQueryData(SESSION_KEY, null);
    },
  });
}
