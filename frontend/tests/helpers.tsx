import { QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { vi } from "vitest";

import { App } from "../src/app/App.tsx";
import { createQueryClient } from "../src/lib/queryClient.ts";
import type { User } from "../src/types/api.ts";

const ALL_READS = [
  "dashboard:read",
  "vessels:read",
  "equipment:read",
  "maintenance:read",
  "fuel:read",
  "missions:read",
  "alerts:read",
  "hse:read",
];

export const ADMIN: User = {
  id: 1,
  email: "demo.admin@ooad.example",
  full_name: "Demo Administrator",
  role: "Administrator",
  permissions: [...ALL_READS, "costs:read", "reports:export", "vessels:write", "maintenance:write"],
};

export const VIEWER: User = {
  id: 5,
  email: "demo.viewer@ooad.example",
  full_name: "Demo Viewer",
  role: "Viewer",
  permissions: ALL_READS,
};

type Answer = { status: number; body?: unknown };

/** Replaces fetch: each "METHOD /path" gets its answer; anything else is a 404. */
/** A route can be a fixed answer or a function of the request body (parsed JSON). */
export function mockApi(routes: Record<string, Answer | ((body: unknown) => Answer)>) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(String(input), "http://localhost");
    const key = `${init?.method ?? "GET"} ${url.pathname.replace("/api/v1", "")}`;
    const route = routes[key];
    const body = init?.body ? JSON.parse(String(init.body)) : undefined;
    const answer = typeof route === "function" ? route(body) : (route ?? { status: 404 });
    return new Response(answer.body === undefined ? null : JSON.stringify(answer.body), {
      status: answer.status,
      headers: { "Content-Type": "application/json" },
    });
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

export function renderApp(path: string) {
  const client = createQueryClient(false);
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

/** The query strings sent to `path` (e.g. "/vessels"), oldest first. */
export function requests(fetchMock: ReturnType<typeof mockApi>, path: string, method = "GET") {
  return fetchMock.mock.calls
    .filter(([, init]) => (init?.method ?? "GET") === method)
    .map(([input, init]) => ({ url: new URL(String(input), "http://localhost"), init }))
    .filter(({ url }) => url.pathname === `/api/v1${path}`)
    .map(({ url, init }) => ({
      params: url.searchParams,
      body: init?.body ? JSON.parse(String(init.body)) : undefined,
    }));
}
