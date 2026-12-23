import { describe, expect, it, vi } from "vitest";

import { describeError } from "../src/components/ui/states.tsx";
import { ApiError, apiRequest } from "../src/lib/api.ts";
import { SESSION_KEY, createQueryClient } from "../src/lib/queryClient.ts";
import { ADMIN, mockApi } from "./helpers.tsx";

describe("apiRequest", () => {
  it("returns the JSON body and sends the session cookie", async () => {
    const fetchMock = mockApi({ "GET /auth/me": { status: 200, body: ADMIN } });
    await expect(apiRequest("/auth/me")).resolves.toEqual(ADMIN);
    expect(fetchMock.mock.calls[0]?.[1]).toMatchObject({ credentials: "same-origin" });
  });

  it("turns the API's detail into the error message", async () => {
    mockApi({ "GET /vessels/SIM-X": { status: 404, body: { detail: "Vessel SIM-X not found" } } });
    await expect(apiRequest("/vessels/SIM-X")).rejects.toMatchObject({
      status: 404,
      message: "Vessel SIM-X not found",
    });
  });

  it("summarizes field errors", async () => {
    mockApi({
      "GET /fuel/daily": { status: 422, body: { detail: [{ loc: ["query", "start"] }] } },
    });
    await expect(apiRequest("/fuel/daily")).rejects.toMatchObject({
      status: 422,
      message: "Some fields are not valid",
    });
  });

  it("reports a network failure as status 0", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    await expect(apiRequest("/auth/me")).rejects.toMatchObject({ status: 0 });
  });
});

describe("error messages", () => {
  it.each([
    [0, "The API did not answer"],
    [401, "Session expired"],
    [403, "No access"],
    [429, "Too many requests"],
    [504, "No answer in time"],
    [500, "Server error"],
  ])("HTTP %i", (status, title) => {
    expect(describeError(new ApiError(status, "x")).title).toBe(title);
  });
});

describe("query client", () => {
  it("forgets the user when any request answers 401", async () => {
    const client = createQueryClient(false);
    client.setQueryData(SESSION_KEY, ADMIN);
    await client
      .fetchQuery({
        queryKey: ["vessels"],
        queryFn: () => Promise.reject(new ApiError(401, "Not authenticated")),
      })
      .catch(() => undefined);
    expect(client.getQueryData(SESSION_KEY)).toBeNull();
  });
});
