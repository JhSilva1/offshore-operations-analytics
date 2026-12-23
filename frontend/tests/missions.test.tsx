import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import type {
  Mission,
  MissionDetail,
  Performance,
  Timeline,
} from "../src/features/missions/model.ts";
import {
  addDays,
  formatDelay,
  pointPercent,
  spanPercent,
  weekTicks,
} from "../src/features/missions/model.ts";
import { ADMIN, VIEWER, mockApi, renderApp, requests } from "./helpers.tsx";

const MISSION: Mission = {
  code: "SIM-MS-0400",
  vessel_code: "SIM-CREW-01",
  mission_type: "CREW_TRANSFER",
  status: "completed",
  origin: "Base Bravo (fictitious)",
  destination: "Unit FPSO-05 (fictitious)",
  planned_start: "2026-10-18T06:00:00Z",
  planned_end: "2026-10-19T06:00:00Z",
  actual_start: "2026-10-18T09:26:06Z",
  actual_end: "2026-10-19T14:06:14Z",
  late: true,
  delay_hours: "8.1",
  estimated_cost_usd: "2400.00",
  actual_cost_usd: "2344.71",
  cost_variance_pct: "-2.30",
};

const DETAIL: MissionDetail = {
  ...MISSION,
  vessel_name: "Northern Frigate",
  mission_type_name: "Crew transfer",
  fuel_consumed_m3: "3.083",
  fuel_records: 3,
  costs_restricted: false,
};

const PERFORMANCE: Performance = {
  period_start: "2026-01-01",
  period_end: "2027-01-01",
  vessel_code: null,
  fleet: {
    missions_completed: 393,
    completed_on_time: 90,
    on_time_pct: "22.9",
    avg_delay_hours: "7.6",
    estimated_cost_usd: "33140800.00",
    actual_cost_usd: "34644797.11",
    cost_variance_pct: "4.54",
  },
  by_type: [
    {
      mission_type: "SUPPLY",
      mission_type_name: "Supply run",
      missions_completed: 195,
      completed_on_time: 51,
      on_time_pct: "26.2",
      avg_delay_hours: "7.1",
      estimated_cost_usd: "11758800.00",
      actual_cost_usd: "12257554.87",
      cost_variance_pct: "4.24",
    },
  ],
  status_counts: { planned: 23, in_progress: 12, completed: 378, cancelled: 11 },
  costs_restricted: false,
};

const TIMELINE: Timeline = {
  start: "2026-12-09",
  end: "2027-01-20",
  now: "2026-12-23T20:00:00Z",
  lanes: [
    { vessel_code: "SIM-AHTS-01", vessel_name: "Golden Heron", missions: [] },
    {
      vessel_code: "SIM-RSV-01",
      vessel_name: "Coral Skua",
      missions: [
        {
          code: "SIM-MS-0466",
          mission_type: "ROV_SUPPORT",
          status: "in_progress",
          start: "2026-12-10T08:00:00Z",
          end: "2026-12-20T06:00:00Z",
          planned_start: "2026-12-10T06:00:00Z",
          planned_end: "2026-12-20T06:00:00Z",
          late: true,
        },
      ],
    },
  ],
};

const page = (items: Mission[]) => ({
  status: 200,
  body: { items, total: items.length, page: 1, page_size: 25, pages: 1 },
});
const empty = { status: 200, body: { items: [], total: 0, page: 1, page_size: 200, pages: 0 } };

describe("timeline geometry", () => {
  it("places a span in the window and cuts what falls outside", () => {
    expect(spanPercent("2026-01-02", "2026-01-03", "2026-01-01", "2026-01-11")).toEqual({
      left: 10,
      width: 10,
    });
    expect(spanPercent("2025-12-20", "2026-01-06", "2026-01-01", "2026-01-11")).toEqual({
      left: 0,
      width: 50,
    });
    expect(spanPercent("2026-02-01", "2026-02-03", "2026-01-01", "2026-01-11")).toBeNull();
    expect(pointPercent("2026-01-06T00:00:00Z", "2026-01-01", "2026-01-11")).toBe(50);
    expect(pointPercent("2026-01-11T00:00:00Z", "2026-01-01", "2026-01-11")).toBeNull();
  });

  it("steps days and weeks in UTC and formats delays", () => {
    expect(addDays("2026-12-23", 14)).toBe("2027-01-06");
    expect(weekTicks("2026-12-09", "2027-01-20")).toEqual([
      "2026-12-09",
      "2026-12-16",
      "2026-12-23",
      "2026-12-30",
      "2027-01-06",
      "2027-01-13",
    ]);
    expect(formatDelay("8.1")).toBe("8.1 h");
    expect(formatDelay("6.0")).toBe("6 h");
    expect(formatDelay("36.0")).toBe("1.5 d");
  });
});

describe("missions pages", () => {
  it("lists missions latest first with how late they ended", async () => {
    const fetchMock = mockApi({
      "GET /auth/me": { status: 200, body: ADMIN },
      "GET /missions": page([MISSION]),
      "GET /vessels": empty,
    });
    renderApp("/missions");
    const table = await screen.findByRole("table", { name: /Missions/ });
    expect(within(table).getByRole("link", { name: MISSION.code })).toHaveAttribute(
      "href",
      "/missions/SIM-MS-0400",
    );
    expect(within(table).getByText("8.1 h late")).toBeInTheDocument();
    expect(requests(fetchMock, "/missions")[0]?.params.get("sort")).toBe("-planned_start");
    expect(screen.getByRole("link", { name: "Export CSV" })).toBeInTheDocument();

    await userEvent.selectOptions(screen.getByLabelText("Status"), "in_progress");
    expect(requests(fetchMock, "/missions").at(-1)?.params.get("status")).toBe("in_progress");
  });

  it("shows the detail read only, with fuel and costs", async () => {
    mockApi({
      "GET /auth/me": { status: 200, body: ADMIN },
      "GET /missions/SIM-MS-0400": { status: 200, body: DETAIL },
    });
    renderApp("/missions/SIM-MS-0400");
    expect(
      await screen.findByRole("heading", {
        name: "Base Bravo (fictitious) → Unit FPSO-05 (fictitious)",
        level: 1,
      }),
    ).toBeInTheDocument();
    expect(screen.getByText("8.1 h past the planned end")).toBeInTheDocument();
    expect(screen.getByText(/3.083 m³ · 3 daily records/)).toBeInTheDocument();
    expect(screen.getByText("of 2,400.00 USD estimated (-2.30%)")).toBeInTheDocument();
    expect(screen.getByText(/Read only/)).toBeInTheDocument();
  });

  it("hides costs from the viewer on the detail", async () => {
    mockApi({
      "GET /auth/me": { status: 200, body: VIEWER },
      "GET /missions/SIM-MS-0400": {
        status: 200,
        body: {
          ...DETAIL,
          estimated_cost_usd: null,
          actual_cost_usd: null,
          cost_variance_pct: null,
          costs_restricted: true,
        },
      },
    });
    renderApp("/missions/SIM-MS-0400");
    expect(await screen.findByText("Needs costs:read")).toBeInTheDocument();
    expect(screen.queryByText("Direct cost")).not.toBeInTheDocument();
  });

  it("shows performance cards and the table by type", async () => {
    const fetchMock = mockApi({
      "GET /auth/me": { status: 200, body: ADMIN },
      "GET /missions/performance": { status: 200, body: PERFORMANCE },
      "GET /vessels": empty,
    });
    renderApp("/missions/performance?from=2026-01&to=2026-12");
    const cards = await screen.findByRole("region", { name: "Mission performance" });
    expect(within(cards).getByText("22.9")).toBeInTheDocument();
    expect(within(cards).getByText(/90 of 393 ended by the planned end/)).toBeInTheDocument();
    expect(within(cards).getByText("+4.54%")).toBeInTheDocument();
    const table = screen.getByRole("table", { name: "Mission performance by type" });
    expect(within(table).getByText("Supply run")).toBeInTheDocument();
    expect(within(table).getByText("+4.24%")).toBeInTheDocument();
    const sent = requests(fetchMock, "/missions/performance")[0]?.params;
    expect([sent?.get("start"), sent?.get("end")]).toEqual(["2026-01-01", "2027-01-01"]);
  });

  it("draws one lane per vessel, marks late bars and moves the window", async () => {
    const fetchMock = mockApi({
      "GET /auth/me": { status: 200, body: VIEWER },
      "GET /missions/timeline": { status: 200, body: TIMELINE },
      "GET /vessels": empty,
    });
    renderApp("/missions/timeline");
    const lanes = await screen.findByRole("list", { name: "Vessels" });
    expect(within(lanes).getByRole("link", { name: "SIM-AHTS-01" })).toBeInTheDocument();
    expect(within(lanes).getByText("No missions")).toBeInTheDocument();
    const bar = within(lanes).getByRole("link", { name: /^SIM-MS-0466, ROV support/ });
    expect(bar).toHaveAccessibleName(expect.stringMatching(/in progress, .* late$/));
    expect(bar).toHaveAttribute("href", "/missions/SIM-MS-0466");

    await userEvent.click(screen.getByRole("button", { name: "2 weeks later" }));
    expect(requests(fetchMock, "/missions/timeline").at(-1)?.params.get("start")).toBe(
      "2026-12-23",
    );
  });
});
