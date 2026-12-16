import { MutationCache, QueryCache, QueryClient } from "@tanstack/react-query";

import { ApiError } from "./api.ts";

export const SESSION_KEY = ["session"] as const;

/**
 * The app's query client. Any request answered 401 means the session cookie expired or was
 * removed: the cached user is cleared, so the protected pages send the user to sign in.
 */
export function createQueryClient(retry: number | false = 1): QueryClient {
  const client: QueryClient = new QueryClient({
    queryCache: new QueryCache({ onError: (error) => onUnauthorized(error) }),
    mutationCache: new MutationCache({ onError: (error) => onUnauthorized(error) }),
    defaultOptions: {
      // One retry hides brief network blips; client errors (4xx) are never retried.
      queries: {
        retry: (count, error) =>
          retry !== false &&
          count < retry &&
          !(error instanceof ApiError && error.status >= 400 && error.status < 500),
      },
    },
  });

  function onUnauthorized(error: unknown) {
    if (error instanceof ApiError && error.status === 401) {
      client.setQueryData(SESSION_KEY, null);
    }
  }

  return client;
}
