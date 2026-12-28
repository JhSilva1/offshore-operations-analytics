import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import type { HseEvent, HseSummary } from "../src/features/hse/model.ts";
import { ADMIN, VIEWER, mockApi, renderApp, requests } from "./helpers.tsx";

const SUMMARY: HseSummary = {
  period_start: "2026-01-01",
  period_end: "2027-01-01",
  vessel_code: null,
  rates: {
    worked_hours: "2028144.0",
    events: 961,
    observations: 708,
    near_misses: 165,
    first_aid: 29,
    medical_treatment: 13,
    lost_time_injuries: 9,
    property_damage: 30,
    environmental: 7,
    recordable_injuries: 22,
    lost_days: 72,
    trir: "2.17",
    ltir: "0.89",
    near_miss_rate: "16.27",
  },
  months: [
    {
      month: "2026-01-01",
      worked_hours: "188640.0",
      events: 90,
      observations: 72,
      near_misses: 11,
      first_aid: 1,
      recordable_injuries: 5,
      lost_time_injuries: 2,
      damage_and_environment: 1,
      trir: "5.30",
    },
  ],
  vessels: [
    {
      vessel_code: "SIM-CREW-01",
      vessel_name: "Northern Frigate",
      worked_hours: "17808.0",
      events: 18,
      near_misses: 0,
      recordable_injuries: 1,
      lost_time_injuries: 1,
      lost_days: 4,
      trir: "11.23",
      events_rate: "202.2",
    },
  ],
  last_lost_time_injury_at: "2026-11-25T17:46:00Z",
  days_since_lost_time_injury: 33,
  open_investigations: 24,
};

const EVENT: HseEvent = {
  code: "SIM-HSE-01065",
  vessel_code: "SIM-RSV-01",
  mission_code: "SIM-MS-0466",
  equipment_code: null,
  occurred_at: "2026-11-30T21:10:00Z",
  event_type: "lost_time_injury",
  severity: "high",
  title: "Back injury while handling a heavy load",
  description: null,
  lost_days: 6,
  status: "open",
  closed_at: null,
};

const empty = { status: 200, body: { items: [], total: 0, page: 1, page_size: 200, pages: 0 } };

describe("HSE pages", () => {
  it("shows the rates, the days since a lost-time injury and the vessels", async () => {
    const fetchMock = mockApi({
      "GET /auth/me": { status: 200, body: VIEWER },
      "GET /hse/summary": { status: 200, body: SUMMARY },
      "GET /vessels": empty,
    });
    renderApp("/hse?from=2026-01&to=2026-12");
    const cards = await screen.findByRole("region", { name: "HSE indicators" });
    expect(within(cards).getByText("2.17")).toBeInTheDocument();
    expect(within(cards).getByText("33")).toBeInTheDocument();
    expect(within(cards).getByText(/9 injuries, 72 days lost/)).toBeInTheDocument();
    const vessels = screen.getByRole("table", { name: "HSE rates by vessel" });
    expect(within(vessels).getByRole("link", { name: "SIM-CREW-01" })).toHaveAttribute(
      "href",
      "/fleet/SIM-CREW-01",
    );
    expect(
      screen.getByRole("table", { name: "HSE events and rates by month" }),
    ).toBeInTheDocument();
    const sent = requests(fetchMock, "/hse/summary")[0]?.params;
    expect([sent?.get("start"), sent?.get("end")]).toEqual(["2026-01-01", "2027-01-01"]);
  });

  it("lists events with links and filters by type", async () => {
    const fetchMock = mockApi({
      "GET /auth/me": { status: 200, body: ADMIN },
      "GET /hse/events": {
        status: 200,
        body: { items: [EVENT], total: 1, page: 1, page_size: 25, pages: 1 },
      },
      "GET /vessels": empty,
    });
    renderApp("/hse/events");
    const table = await screen.findByRole("table", { name: "HSE events, latest first" });
    expect(within(table).getByText("6 days lost")).toBeInTheDocument();
    expect(within(table).getByRole("link", { name: "SIM-MS-0466" })).toHaveAttribute(
      "href",
      "/missions/SIM-MS-0466",
    );
    expect(screen.getByRole("link", { name: "Export CSV" })).toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText("Type"), "near_miss");
    expect(requests(fetchMock, "/hse/events").at(-1)?.params.get("event_type")).toBe("near_miss");
  });
});
