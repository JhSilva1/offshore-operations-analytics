import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeAll, describe, expect, it } from "vitest";

import type { DashboardKpis, MonthlyTrend, VesselComparison } from "../src/types/api.ts";
import { ADMIN, VIEWER, mockApi, renderApp } from "./helpers.tsx";

const PERIOD = { start: "2025-12-01", end: "2026-12-01" };

function card(key: string, label: string, unit: string, value: string | null, details = {}) {
  return { key, label, unit, better: "higher" as const, value, restricted: false, details };
}

const KPIS: DashboardKpis = {
  notice: "Simulated data",
  period: PERIOD,
  vessel_code: null,
  budget_months_complete: true,
  overdue_orders: 8,
  cards: [
    card("fleet_utilization", "Fleet utilization", "%", "54.5", {
      mission_hours: "114600.0",
      available_hours: "210240.0",
    }),
    card("total_operating_cost", "Total operating cost", "USD", "168742730.14"),
    {
      ...card("budget_variance", "Budget variance", "%", "-0.34", {
        actual_usd: "160000000.00",
        budget_usd: "160544000.00",
      }),
      better: "closer_to_zero",
    },
    card("fuel_consumption", "Fuel consumption", "m3", "61253.008", {
      fuel_m3_per_operating_hour: "0.5117",
    }),
    card("co2_emissions", "CO2 emissions (estimated)", "t", "166920.6"),
    card("mtbf", "MTBF", "h", "9410.1", { run_hours: "423454.5", failures: 45 }),
    card("mttr", "MTTR", "h", null, { repairs: 0 }),
    card("maintenance_compliance", "Maintenance compliance", "%", "85.5", {
      orders_due: 200,
      completed_on_time: 171,
    }),
  ],
};

const RESTRICTED: DashboardKpis = {
  ...KPIS,
  cards: KPIS.cards.map((item) =>
    ["total_operating_cost", "budget_variance"].includes(item.key)
      ? { ...item, value: null, restricted: true, details: {} }
      : item,
  ),
};

const MONTHLY: MonthlyTrend = {
  notice: "Simulated data",
  period: PERIOD,
  vessel_code: null,
  costs_restricted: false,
  months: [
    {
      month: "2025-12-01",
      end: "2026-01-01",
      fleet_utilization_pct: "52.1",
      fuel_consumed_m3: "5100.250",
      co2_estimated_t: "13898.7",
      total_operating_cost_usd: "14000000.00",
      actual_usd: "13500000.00",
      budget_usd: "13600000.00",
    },
    {
      month: "2026-01-01",
      end: "2026-02-01",
      fleet_utilization_pct: "55.0",
      fuel_consumed_m3: "5200.000",
      co2_estimated_t: "14170.5",
      total_operating_cost_usd: "14100000.00",
      actual_usd: "13600000.00",
      budget_usd: "13600000.00",
    },
  ],
};

const VESSELS: VesselComparison = {
  notice: "Simulated data",
  period: PERIOD,
  costs_restricted: false,
  vessels: [
    {
      vessel_code: "SIM-AHTS-01",
      vessel_name: "Austral Gannet",
      vessel_type: "AHTS",
      status: "operating",
      fleet_utilization_pct: "61.2",
      fuel_consumed_m3: "3000.000",
      fuel_m3_per_operating_hour: "0.7000",
      total_operating_cost_usd: "9000000.00",
      budget_variance_pct: "1.25",
    },
    {
      vessel_code: "SIM-PSV-01",
      vessel_name: "Coral Petrel",
      vessel_type: "PSV",
      status: "standby",
      fleet_utilization_pct: "40.0",
      fuel_consumed_m3: "2000.000",
      fuel_m3_per_operating_hour: "0.4000",
      total_operating_cost_usd: "7000000.00",
      budget_variance_pct: "-2.00",
    },
  ],
};

const SUMMARY_TEXT = "From Dec 2025 to Nov 2026 fleet utilization was 54.5%.";

function api(user = ADMIN, kpis = KPIS) {
  return mockApi({
    "GET /auth/me": { status: 200, body: user },
    "POST /assistant/summary": (body) => ({
      status: 200,
      body: {
        notice: "Simulated data",
        summary: (body as { vessel_code?: string }).vessel_code
          ? "Template sentences for one vessel."
          : SUMMARY_TEXT,
        source: (body as { vessel_code?: string }).vessel_code ? "template" : "model",
        reason: (body as { vessel_code?: string }).vessel_code ? "no model configured" : null,
        unsupported_numbers: [],
        citation: { tool: "get_kpis", source: "KPI reference queries", ...PERIOD },
        model: "qwen3:4b-instruct",
        seconds: 41.2,
      },
    }),
    "GET /dashboard/kpis": { status: 200, body: kpis },
    "GET /dashboard/monthly": {
      status: 200,
      body: { ...MONTHLY, costs_restricted: user !== ADMIN },
    },
    "GET /dashboard/vessels": {
      status: 200,
      body: { ...VESSELS, costs_restricted: user !== ADMIN },
    },
  });
}

function requested(fetchMock: ReturnType<typeof mockApi>, path: string): URLSearchParams[] {
  return fetchMock.mock.calls
    .map(([input]) => new URL(String(input), "http://localhost"))
    .filter((url) => url.pathname === `/api/v1${path}`)
    .map((url) => url.searchParams);
}

describe("executive dashboard", () => {
  // The page is loaded on demand (React.lazy); load it once up front so the first test does
  // not spend its waiting time importing the chart library.
  beforeAll(async () => {
    await import("../src/features/dashboard/DashboardPage.tsx");
  });

  it("shows the cards with the API's exact values and the overdue orders", async () => {
    const fetchMock = api();
    renderApp("/?from=2025-12&to=2026-11");
    const cards = await screen.findByRole("list", { name: "Key figures" });
    expect(within(cards).getByText("$168.7M")).toBeInTheDocument();
    expect(within(cards).getByText("168,742,730.14 USD")).toBeInTheDocument();
    expect(within(cards).getByText("-0.34%")).toBeInTheDocument();
    expect(within(cards).getByText("61,253.008")).toBeInTheDocument();
    expect(within(cards).getByText("0.5117 m³ per hour at sea")).toBeInTheDocument();
    expect(within(cards).getByText("171 of 200 orders done on time")).toBeInTheDocument();
    expect(within(cards).getByText("No data in this period")).toBeInTheDocument(); // MTTR null
    expect(screen.getByText(/8 maintenance orders were still open/)).toBeInTheDocument();
    const [params] = requested(fetchMock, "/dashboard/kpis");
    expect(params?.get("start")).toBe("2025-12-01");
    expect(params?.get("end")).toBe("2026-12-01"); // last month inclusive, end exclusive
    expect(params?.has("vessel_code")).toBe(false);
  });

  it("writes a summary of the period on request, for the period shown", async () => {
    const user = userEvent.setup();
    const fetchMock = api();
    renderApp("/?from=2025-12&to=2026-11");
    await screen.findByRole("list", { name: "Key figures" });

    await user.click(screen.getByRole("button", { name: "Write a summary" }));

    expect(await screen.findByText(SUMMARY_TEXT)).toBeInTheDocument();
    expect(
      screen.getByText(/Worded by qwen3:4b-instruct; every figure checked against the KPIs/),
    ).toBeInTheDocument();
    const posted = fetchMock.mock.calls.find(
      ([input, init]) => String(input).endsWith("/assistant/summary") && init?.method === "POST",
    );
    expect(JSON.parse(String(posted?.[1]?.body))).toEqual(PERIOD);
    expect(screen.getByRole("button", { name: "Write again" })).toBeInTheDocument();
  });

  it("says when the summary is built from fixed sentences", async () => {
    const user = userEvent.setup();
    api();
    renderApp("/?from=2025-12&to=2026-11&vessel=SIM-PSV-02");
    await screen.findByRole("list", { name: "Key figures" });

    await user.click(screen.getByRole("button", { name: "Write a summary" }));

    expect(await screen.findByText("Template sentences for one vessel.")).toBeInTheDocument();
    expect(screen.getByText(/fixed sentences \(no model configured\)/)).toBeInTheDocument();
  });

  it("hides costs from the viewer", async () => {
    api(VIEWER, RESTRICTED);
    renderApp("/?from=2025-12&to=2026-11");
    const cards = await screen.findByRole("list", { name: "Key figures" });
    expect(within(cards).getAllByText(/Needs the/)).toHaveLength(2);
    const table = await screen.findByRole("table", { name: /Vessel comparison/ });
    expect(within(table).queryByRole("columnheader", { name: /Cost USD/ })).not.toBeInTheDocument();
    expect(screen.getByText(/Cost columns are hidden/)).toBeInTheDocument();
    const months = screen.getByRole("table", { name: "Monthly values" });
    expect(
      within(months).queryByRole("columnheader", { name: "Budget USD" }),
    ).not.toBeInTheDocument();
  });

  it("refuses a range that ends before it starts, without calling the API", async () => {
    const fetchMock = api();
    renderApp("/?from=2026-06&to=2026-01");
    expect(await screen.findByRole("alert")).toHaveTextContent("must not be before");
    expect(requested(fetchMock, "/dashboard/kpis")).toHaveLength(0);
  });

  it("filters by vessel", async () => {
    const fetchMock = api();
    renderApp("/?from=2025-12&to=2026-11");
    const select = await screen.findByLabelText("Vessel");
    await screen.findByRole("option", { name: /SIM-PSV-01/ });
    await userEvent.selectOptions(select, "SIM-PSV-01");
    expect(await screen.findByText(/Vessel SIM-PSV-01/)).toBeInTheDocument();
    const last = requested(fetchMock, "/dashboard/kpis").at(-1);
    expect(last?.get("vessel_code")).toBe("SIM-PSV-01");
  });

  it("sorts the vessel table", async () => {
    api();
    renderApp("/?from=2025-12&to=2026-11");
    const table = await screen.findByRole("table", { name: /Vessel comparison/ });
    const firstVessel = () => within(table).getAllByRole("rowheader")[0]?.textContent;
    expect(firstVessel()).toContain("SIM-AHTS-01");
    await userEvent.click(within(table).getByRole("button", { name: "Budget variance" }));
    expect(within(table).getByRole("columnheader", { name: /Budget variance/ })).toHaveAttribute(
      "aria-sort",
      "descending",
    );
    expect(firstVessel()).toContain("SIM-AHTS-01"); // +1.25 before -2.00
    await userEvent.click(within(table).getByRole("button", { name: /Budget variance/ }));
    expect(firstVessel()).toContain("SIM-PSV-01");
  });

  it("offers the monthly values as a table", async () => {
    api();
    renderApp("/?from=2025-12&to=2026-11");
    const table = await screen.findByRole("table", { name: "Monthly values" });
    expect(within(table).getByRole("rowheader", { name: "Dec 2025" })).toBeInTheDocument();
    expect(within(table).getByText("5,100.250")).toBeInTheDocument();
  });

  it("shows the API's message when the period is refused", async () => {
    mockApi({
      "GET /auth/me": { status: 200, body: ADMIN },
      "GET /dashboard/kpis": { status: 422, body: { detail: "the period can be at most 5 years" } },
      "GET /dashboard/monthly": { status: 200, body: MONTHLY },
      "GET /dashboard/vessels": { status: 200, body: VESSELS },
    });
    renderApp("/?from=2025-12&to=2026-11");
    expect(await screen.findByText("the period can be at most 5 years")).toBeInTheDocument();
  });
});
