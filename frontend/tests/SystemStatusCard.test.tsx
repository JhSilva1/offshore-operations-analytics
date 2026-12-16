import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { SystemStatusCard } from "../src/features/system-status/SystemStatusCard.tsx";

function renderCard() {
  // retry: false so error states appear immediately in tests
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <SystemStatusCard />
    </QueryClientProvider>,
  );
}

function mockFetch(status: number, body: unknown) {
  const fetchMock = vi.fn().mockResolvedValue(
    new Response(JSON.stringify(body), {
      status,
      headers: { "Content-Type": "application/json" },
    }),
  );
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

describe("SystemStatusCard", () => {
  it("shows API online and database connected when health is ok", async () => {
    const fetchMock = mockFetch(200, { status: "ok", database: "ok" });

    renderCard();

    expect(await screen.findByText("online")).toBeInTheDocument();
    expect(screen.getByText("connected")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith("/api/v1/health", expect.anything());
  });

  it("shows database unavailable when the API answers 503", async () => {
    mockFetch(503, { status: "degraded", database: "unavailable" });

    renderCard();

    expect(await screen.findByText("unavailable")).toBeInTheDocument();
    expect(screen.getByText("online")).toBeInTheDocument();
  });

  it("shows an alert when the API cannot be reached", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));

    renderCard();

    expect(await screen.findByRole("alert")).toHaveTextContent("The API did not answer");
    expect(screen.getByText("unreachable")).toBeInTheDocument();
  });
});
