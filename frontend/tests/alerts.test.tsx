import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import type { Alert, AlertSummary } from "../src/features/alerts/model.ts";
import { ADMIN, VIEWER, mockApi, renderApp, requests } from "./helpers.tsx";

const MANAGER = { ...ADMIN, permissions: [...ADMIN.permissions, "alerts:write"] };

const OVERDUE: Alert = {
  id: 7,
  rule_code: "MAINTENANCE_OVERDUE",
  severity: "warning",
  state: "open",
  title: "Maintenance order MO-2026-0042 is overdue",
  message: "Oil change on SIM-PSV-01-ME1 (high priority, scheduled) was due on 2026-11-10.",
  vessel_code: "SIM-PSV-01",
  equipment_code: "SIM-PSV-01-ME1",
  order_code: "MO-2026-0042",
  triggered_at: "2026-11-11T00:00:00Z",
  acknowledged_at: null,
  acknowledged_by: null,
  resolved_at: null,
  resolved_by: null,
  resolution_note: null,
  context: {},
  costs_restricted: false,
};

const RESOLVED: Alert = {
  ...OVERDUE,
  id: 8,
  rule_code: "EQUIPMENT_ANOMALY",
  severity: "info",
  state: "resolved",
  title: "Sensor anomaly on SIM-PSV-01-ME1: spikes in vibration_mm_s",
  order_code: null,
  resolved_at: "2026-09-04T12:00:00Z",
  resolved_by: "rule",
};

const SUMMARY: AlertSummary = {
  open: 3,
  acknowledged: 1,
  by_severity: { critical: 1, warning: 2, info: 1 },
};

const page = (items: Alert[]) => ({
  status: 200,
  body: { items, total: items.length, page: 1, page_size: 25, pages: 1 },
});
const empty = { status: 200, body: { items: [], total: 0, page: 1, page_size: 200, pages: 0 } };

describe("alerts page", () => {
  it("shows the waiting count in the menu and the list with links", async () => {
    const fetchMock = mockApi({
      "GET /auth/me": { status: 200, body: VIEWER },
      "GET /alerts": page([OVERDUE, RESOLVED]),
      "GET /alerts/summary": { status: 200, body: SUMMARY },
      "GET /vessels": empty,
    });
    renderApp("/alerts");
    const nav = await screen.findByRole("navigation", { name: "Main" });
    const menuLink = within(nav).getByRole("link", { name: /^Alerts/ });
    await waitFor(() => expect(menuLink).toHaveTextContent("Alerts3 waiting"));
    const list = await screen.findByRole("region", { name: "Alerts" });
    expect(within(list).getByRole("heading", { name: OVERDUE.title })).toBeInTheDocument();
    expect(within(list).getByRole("link", { name: "MO-2026-0042" })).toHaveAttribute(
      "href",
      "/maintenance/orders/MO-2026-0042",
    );
    expect(within(list).getByText("Waiting for someone to acknowledge it")).toBeInTheDocument();
    expect(within(list).getByText(/Resolved by the rule/)).toBeInTheDocument();
    // The viewer cannot act on alerts.
    expect(within(list).queryByRole("button", { name: /Acknowledge/ })).not.toBeInTheDocument();
    const sent = requests(fetchMock, "/alerts")[0]?.params;
    expect([sent?.get("state"), sent?.get("sort")]).toEqual(["unresolved", "-severity"]);
  });

  it("filters by state and rule", async () => {
    const fetchMock = mockApi({
      "GET /auth/me": { status: 200, body: VIEWER },
      "GET /alerts": page([]),
      "GET /alerts/summary": { status: 200, body: { ...SUMMARY, open: 0 } },
      "GET /vessels": empty,
    });
    renderApp("/alerts");
    expect(await screen.findByText("Nothing waits: no alert is open")).toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText("State"), "resolved");
    await userEvent.selectOptions(screen.getByLabelText("Rule"), "BUDGET_OVERRUN");
    const last = requests(fetchMock, "/alerts").at(-1)?.params;
    expect([last?.get("state"), last?.get("rule_code")]).toEqual(["resolved", "BUDGET_OVERRUN"]);
  });

  it("acknowledges, then resolves with a note", async () => {
    const fetchMock = mockApi({
      "GET /auth/me": { status: 200, body: MANAGER },
      "GET /alerts": page([OVERDUE]),
      "GET /alerts/summary": { status: 200, body: SUMMARY },
      "GET /vessels": empty,
      "POST /alerts/7/acknowledge": { status: 200, body: { ...OVERDUE, state: "acknowledged" } },
      "POST /alerts/7/resolve": { status: 200, body: { ...OVERDUE, state: "resolved" } },
    });
    renderApp("/alerts");
    await userEvent.click(
      await screen.findByRole("button", { name: `Acknowledge: ${OVERDUE.title}` }),
    );
    expect(requests(fetchMock, "/alerts/7/acknowledge", "POST")).toHaveLength(1);
    expect(screen.getByRole("link", { name: "Export CSV" })).toHaveAttribute(
      "href",
      expect.stringContaining("/api/v1/alerts/export.csv?state=unresolved"),
    );

    await userEvent.click(screen.getByRole("button", { name: `Resolve…: ${OVERDUE.title}` }));
    await userEvent.type(screen.getByLabelText("What was done (optional)"), "Order rescheduled.");
    await userEvent.click(screen.getByRole("button", { name: "Resolve alert" }));
    const call = fetchMock.mock.calls.find(([url]) => String(url).endsWith("/alerts/7/resolve"));
    expect(JSON.parse(String(call?.[1]?.body))).toEqual({ note: "Order rescheduled." });
  });

  it("explains a refused action", async () => {
    mockApi({
      "GET /auth/me": { status: 200, body: MANAGER },
      "GET /alerts": page([OVERDUE]),
      "GET /alerts/summary": { status: 200, body: SUMMARY },
      "GET /vessels": empty,
      "POST /alerts/7/acknowledge": {
        status: 409,
        body: { detail: "Alert 7 is already acknowledged" },
      },
    });
    renderApp("/alerts");
    await userEvent.click(
      await screen.findByRole("button", { name: `Acknowledge: ${OVERDUE.title}` }),
    );
    expect(await screen.findByRole("alert")).toBeInTheDocument();
  });
});
