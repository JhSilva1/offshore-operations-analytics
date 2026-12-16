// Small HTTP helper. All requests go to the same origin under /api/v1,
// which Vite (development) or nginx (Docker) forwards to the backend.

import type { HealthResponse } from "../types/api.ts";

export const API_BASE = "/api/v1";

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

/**
 * GET /health. A 503 is a valid answer here (API up, database down),
 * so its body is returned instead of being treated as a failure.
 */
export async function fetchHealth(signal?: AbortSignal): Promise<HealthResponse> {
  const response = await fetch(`${API_BASE}/health`, { signal });
  if (response.ok || response.status === 503) {
    return (await response.json()) as HealthResponse;
  }
  throw new ApiError(response.status, `Health check failed with HTTP ${response.status}`);
}
