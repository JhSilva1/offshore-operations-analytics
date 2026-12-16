// Small HTTP helper. All requests go to the same origin under /api/v1,
// which Vite (development) or nginx (Docker) forwards to the backend.
// The session is an httpOnly cookie set by POST /auth/login: the browser sends it by itself
// and page scripts can never read it (ADR-0009).

import type { HealthResponse } from "../types/api.ts";

export const API_BASE = "/api/v1";

/** status 0 means the API did not answer at all (network error, backend down). */
export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

type RequestOptions = {
  method?: "GET" | "POST" | "PATCH";
  body?: unknown;
  signal?: AbortSignal;
};

async function errorMessage(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as { detail?: unknown };
    if (typeof body.detail === "string") return body.detail;
    if (Array.isArray(body.detail)) return "Some fields are not valid";
  } catch {
    // not JSON: fall through to the generic message
  }
  return `HTTP ${response.status}`;
}

/** Calls the API and returns the JSON body; any answer other than 2xx throws an ApiError. */
export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = "GET", body, signal } = options;
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method,
      signal,
      credentials: "same-origin",
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError(0, "The API did not answer");
  }
  if (!response.ok) {
    throw new ApiError(response.status, await errorMessage(response));
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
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
