import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeAll, describe, expect, it } from "vitest";

import type { CostLine, CostMonthly, CostSummary } from "../src/features/costs/model.ts";
import type { FuelRecord, FuelSummary } from "../src/features/fuel/model.ts";
import { periodDays } from "../src/features/fuel/model.ts";
import { ADMIN, VIEWER, mockApi, renderApp, requests } from "./helpers.tsx";

const YEAR = "?from=2025-12&to=2026-11";
const empty = { status: 200, body: { items: [], total: 0, page: 1, page_size: 200, pages: 0 } };
const page = <T,>(items: T[]) => ({
  status: 200,
  body: { items, total: items.length, page: 1, page_size: 25, pages: 1 },
});

const FUEL: FuelSummary = {
  period: { start: "2025-12-01", end: "2026-12-01" },
  vessel_code: null,
  totals: {
    fuel_consumed_m3: "61253.008",
    operating_hours: "119700.00",
    fuel_m3_per_operating_hour: "0.5117",
    co2_estimated_t: "166920.6",
  },
  by_mode: [
    {
      operating_mode: "transit",
      fuel_consumed_m3: "30000.000",
      operating_hours: "40000.00",
      fuel_m3_per_hour: "0.7500",
      share_pct: "48.98",
    },
    {
      operating_mode: "dp_operation",
      fuel_consumed_m3: "20000.000",
      operating_hours: "45000.00",
      fuel_m3_per_hour: "0.4444",
      share_pct: "32.65",
    },
    {
      operating_mode: "standby",
      fuel_consumed_m3: "10000.000",
      operating_hours: "34700.00",
      fuel_m3_per_hour: "0.2882",
      share_pct: "16.33",
    },
    {
      operating_mode: "port",
      fuel_consumed_m3: "1253.008",
      operating_hours: "20000.00",
      fuel_m3_per_hour: "0.0627",
      share_pct: "2.05",
    },
  ],
};

const RECORD: FuelRecord = {
  vessel_code: "SIM-PSV-03",
  record_date: "2026-11-30",
  operating_mode: "transit",
  operating_hours: "10.00",
  fuel_type: "MGO",
  fuel_consumed_m3: "7.500",
  distance_nm: "110.0",
  mission_code: "SIM-MS-0437",
  fuel_price_usd_per_m3: "700.00",
  fuel_cost_usd: "5250.00",
};

const SUMMARY: CostSummary = {
  period: { start: "2025-12-01", end: "2026-12-01" },
  vessel_code: null,
  total_operating_cost_usd: "168742730.14",
  by_category: [
    { category_code: "CREW", category_name: "Crew", amount_usd: "90000000.00", share_pct: "53.34" },
    { category_code: "FUEL", category_name: "Fuel", amount_usd: "42000000.00", share_pct: "24.89" },
  ],
  by_vessel: [
    {
      vessel_code: "SIM-RSV-01",
      vessel_name: "Silver Frigate",
      amount_usd: "12000000.00",
      share_pct: "7.11",
    },
    { vessel_code: null, vessel_name: null, amount_usd: "5000000.00", share_pct: "2.96" },
  ],
  by_cost_center: [
    { cost_center: "CC-PSV", amount_usd: "60000000.00", share_pct: "35.56" },
    { cost_center: "CC-HQ", amount_usd: "5000000.00", share_pct: "2.96" },
  ],
};

const MONTHLY: CostMonthly = {
  budget_months_complete: true,
  period_total: {
    actual_usd: "163742730.14",
    budget_usd: "164300000.00",
    budget_variance_pct: "-0.34",
  },
  months: [
    {
      month: "2025-12-01",
      end: "2026-01-01",
      total_operating_cost_usd: "14000000.00",
      actual_usd: "13500000.00",
      budget_usd: "13600000.00",
      budget_variance_pct: "-0.74",
    },
  ],
};

const LINES: CostLine[] = [
  {
    incurred_on: "2026-11-30",
    vessel_code: null,
    category_code: "OPERATIONS",
    cost_center: "CC-HQ",
    amount: "25000.00",
    currency: "USD",
    description: "Head office rent",
    source: "generated",
    maintenance_order_code: null,
    from_fuel_record: false,
  },
  {
    incurred_on: "2026-11-29",
    vessel_code: "SIM-PSV-03",
    category_code: "MAINTENANCE",
    cost_center: "CC-PSV",
    amount: "1800.00",
    currency: "USD",
    description: "Labor",
    source: "manual",
    maintenance_order_code: "SIM-MO-00466",
    from_fuel_record: false,
  },
];

describe("fuel page", () => {
  beforeAll(async () => {
    await import("../src/features/fuel/FuelPage.tsx");
  });

  function api(user = ADMIN) {
    return mockApi({
      "GET /auth/me": { status: 200, body: user },
      "GET /vessels": empty,
      "GET /fuel/summary": { status: 200, body: FUEL },
      "GET /fuel/daily": { status: 200, body: { days: [] } },
      "GET /fuel/monthly": { status: 200, body: { months: [] } },
      "GET /fuel/records": page([RECORD]),
    });
  }

  it("shows the API's figures, the split by mode and daily values for a year", async () => {
    const fetchMock = api();
    renderApp(`/fuel${YEAR}`);
    const figures = await screen.findByRole("region", { name: "Fuel figures" });
    expect(within(figures).getByText("61,253.008")).toBeInTheDocument();
    expect(within(figures).getByText("0.5117")).toBeInTheDocument();
    expect(within(figures).getByText("166,920.6")).toBeInTheDocument();
    const modes = screen.getByRole("table", { name: "By operating mode" });
    expect(
      within(modes).getByRole("rowheader", { name: "Dynamic positioning (DP)" }),
    ).toBeInTheDocument();
    expect(within(modes).getByText("48.98%")).toBeInTheDocument();
    await waitFor(() => expect(requests(fetchMock, "/fuel/daily")).toHaveLength(1));
    expect(requests(fetchMock, "/fuel/daily")[0]?.params.get("end")).toBe("2026-12-01");
    expect(requests(fetchMock, "/fuel/monthly")).toHaveLength(0);
  });

  it("goes month by month for periods over 366 days", async () => {
    const fetchMock = api();
    renderApp("/fuel?from=2024-12&to=2026-11");
    await screen.findByRole("region", { name: "Fuel figures" });
    await waitFor(() => expect(requests(fetchMock, "/fuel/monthly")).toHaveLength(1));
    expect(requests(fetchMock, "/fuel/daily")).toHaveLength(0);
  });

  it("lists records, filters by mode, and shows prices only with costs:read", async () => {
    const fetchMock = api(VIEWER);
    renderApp(`/fuel${YEAR}`);
    const table = await screen.findByRole("table", { name: /Fuel records/ });
    expect(within(table).getByText("SIM-MS-0437")).toBeInTheDocument();
    expect(within(table).queryByRole("columnheader", { name: "Cost USD" })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Export CSV" })).not.toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText("Operating mode"), "port");
    await waitFor(() =>
      expect(requests(fetchMock, "/fuel/records").at(-1)?.params.get("operating_mode")).toBe(
        "port",
      ),
    );
    expect(requests(fetchMock, "/fuel/records").at(-1)?.params.get("start")).toBe("2025-12-01");
  });

  it("adds price, cost and CSV for roles that may see them", async () => {
    api(ADMIN);
    renderApp(`/fuel${YEAR}`);
    const table = await screen.findByRole("table", { name: /Fuel records/ });
    expect(within(table).getByText("5,250.00")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Export CSV" }).getAttribute("href")).toContain(
      "/api/v1/fuel/records/export.csv?start=2025-12-01&end=2026-12-01",
    );
  });
});

describe("costs page", () => {
  beforeAll(async () => {
    await import("../src/features/costs/CostsPage.tsx");
  });

  function api() {
    return mockApi({
      "GET /auth/me": { status: 200, body: ADMIN },
      "GET /vessels": empty,
      "GET /costs/summary": { status: 200, body: SUMMARY },
      "GET /costs/monthly": { status: 200, body: MONTHLY },
      "GET /costs/lines": page(LINES),
    });
  }

  it("shows totals against budget and the splits", async () => {
    api();
    renderApp(`/costs${YEAR}`);
    const figures = await screen.findByRole("region", { name: "Cost figures" });
    expect(within(figures).getByText("$168.7M")).toBeInTheDocument();
    expect(within(figures).getByText("168,742,730.14 USD")).toBeInTheDocument();
    expect(within(figures).getByText("-0.34%")).toBeInTheDocument();
    const vessels = screen.getByRole("table", { name: "By vessel" });
    expect(within(vessels).getByRole("rowheader", { name: "Head office" })).toBeInTheDocument();
    expect(within(vessels).getByRole("link", { name: "SIM-RSV-01" })).toBeInTheDocument();
    expect(screen.getByRole("table", { name: "By category" })).toHaveTextContent("53.34%");
  });

  it("lists the ledger with links to orders and filters it", async () => {
    const fetchMock = api();
    renderApp(`/costs${YEAR}`);
    const table = await screen.findByRole("table", { name: /Cost ledger/ });
    expect(within(table).getByText("Head office")).toBeInTheDocument();
    expect(within(table).getByRole("link", { name: "SIM-MO-00466" })).toHaveAttribute(
      "href",
      "/maintenance/orders/SIM-MO-00466",
    );
    await screen.findByRole("option", { name: "CC-HQ" });
    await userEvent.selectOptions(screen.getByLabelText("Cost center"), "CC-HQ");
    await userEvent.selectOptions(screen.getByLabelText("Vessel or head office"), "true");
    await waitFor(() =>
      expect(requests(fetchMock, "/costs/lines").at(-1)?.params.get("head_office")).toBe("true"),
    );
    expect(requests(fetchMock, "/costs/lines").at(-1)?.params.get("cost_center")).toBe("CC-HQ");
  });

  it("keeps the viewer out", async () => {
    mockApi({ "GET /auth/me": { status: 200, body: VIEWER } });
    renderApp("/costs");
    expect(await screen.findByRole("heading", { name: "No access" })).toBeInTheDocument();
  });
});

describe("period length", () => {
  it("counts the days between start and the exclusive end", () => {
    expect(periodDays("2025-12-01", "2026-12-01")).toBe(365);
    expect(periodDays("2023-12-01", "2024-12-01")).toBe(366);
  });
});
