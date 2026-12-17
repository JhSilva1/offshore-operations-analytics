import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import type { Order, OrderDetail, Reliability } from "../src/features/maintenance/model.ts";
import { emptyForm, toBody, validate } from "../src/features/maintenance/model.ts";
import { ADMIN, VIEWER, mockApi, renderApp, requests } from "./helpers.tsx";

const ORDER: Order = {
  code: "SIM-MO-00042",
  equipment_code: "SIM-PSV-03-ME1",
  vessel_code: "SIM-PSV-03",
  maintenance_type: "CORRECTIVE",
  priority: "high",
  status: "open",
  title: "Replace fuel injector",
  failure_mode: "Fuel injector failure",
  opened_at: "2026-11-02T09:00:00Z",
  due_date: "2026-11-20",
  started_at: null,
  completed_at: null,
  downtime_hours: null,
  labor_cost: null,
  parts_cost: null,
  overdue: true,
  days_overdue: 11,
};

const DETAIL: OrderDetail = {
  ...ORDER,
  description: "Injector 3 leaking.",
  equipment_name: "Main engine 1",
  equipment_criticality: "critical",
  vessel_name: "Silver Heron",
  costs_restricted: false,
};

const RELIABILITY: Reliability = {
  period_start: "2025-12-01",
  period_end: "2026-12-01",
  vessel_code: null,
  fleet: { run_hours: "423454.5", failures: 45, mtbf_h: "9410.1", repairs: 41, mttr_h: "42.2" },
  equipment: [
    {
      equipment_code: "SIM-PSV-03-ME1",
      equipment_name: "Main engine 1",
      vessel_code: "SIM-PSV-03",
      equipment_type: "MAIN_ENGINE",
      run_hours: "3100.0",
      failures: 3,
      mtbf_h: "1033.3",
      repairs: 3,
      mttr_h: "51.5",
    },
  ],
};

const page = (items: Order[]) => ({
  status: 200,
  body: { items, total: items.length, page: 1, page_size: 25, pages: 1 },
});
const empty = { status: 200, body: { items: [], total: 0, page: 1, page_size: 200, pages: 0 } };
const ORDER_PATH = `/maintenance/orders/${ORDER.code}`;

describe("orders list", () => {
  it("lists orders newest first, with how late they are", async () => {
    const fetchMock = mockApi({
      "GET /auth/me": { status: 200, body: ADMIN },
      "GET /maintenance/orders": page([ORDER]),
      "GET /vessels": empty,
    });
    renderApp("/maintenance");
    const table = await screen.findByRole("table", { name: /Maintenance orders/ });
    expect(within(table).getByRole("link", { name: ORDER.code })).toHaveAttribute(
      "href",
      ORDER_PATH,
    );
    expect(within(table).getByText("11 days late")).toBeInTheDocument();
    expect(requests(fetchMock, "/maintenance/orders")[0]?.params.get("sort")).toBe("-opened_at");
    expect(screen.getByRole("link", { name: "New order" })).toBeInTheDocument();
  });

  it("filters by the equipment in the address and by overdue", async () => {
    const fetchMock = mockApi({
      "GET /auth/me": { status: 200, body: ADMIN },
      "GET /maintenance/orders": page([ORDER]),
      "GET /vessels": empty,
    });
    renderApp(`/maintenance?equipment_code=${ORDER.equipment_code}`);
    await screen.findByRole("table", { name: /Maintenance orders/ });
    expect(requests(fetchMock, "/maintenance/orders")[0]?.params.get("equipment_code")).toBe(
      ORDER.equipment_code,
    );
    expect(screen.getByRole("link", { name: "New order" })).toHaveAttribute(
      "href",
      `/maintenance/new?equipment_code=${ORDER.equipment_code}`,
    );
    await userEvent.click(screen.getByLabelText("Only overdue"));
    await waitFor(() =>
      expect(requests(fetchMock, "/maintenance/orders").at(-1)?.params.get("overdue")).toBe("true"),
    );
    await userEvent.click(screen.getByRole("button", { name: /Remove the equipment filter/ }));
    await waitFor(() =>
      expect(requests(fetchMock, "/maintenance/orders").at(-1)?.params.has("equipment_code")).toBe(
        false,
      ),
    );
  });

  it("offers no new order to the viewer", async () => {
    mockApi({
      "GET /auth/me": { status: 200, body: VIEWER },
      "GET /maintenance/orders": page([ORDER]),
      "GET /vessels": empty,
    });
    renderApp("/maintenance");
    await screen.findByRole("table", { name: /Maintenance orders/ });
    expect(screen.queryByRole("link", { name: "New order" })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Export CSV" })).not.toBeInTheDocument();
  });
});

describe("order workflow", () => {
  /** The order changes with each PATCH, as the real API would answer. */
  function api(order: OrderDetail) {
    let current = order;
    return mockApi({
      "GET /auth/me": { status: 200, body: ADMIN },
      [`GET ${ORDER_PATH}`]: () => ({ status: 200, body: current }),
      [`PATCH ${ORDER_PATH}`]: (body) => {
        current = { ...current, ...(body as Partial<OrderDetail>) };
        return { status: 200, body: current };
      },
    });
  }

  it("starts work on an open order", async () => {
    const fetchMock = api(DETAIL);
    renderApp(ORDER_PATH);
    const step = await screen.findByRole("region", { name: "Next step" });
    expect(
      within(step)
        .getAllByRole("button")
        .map((b) => b.textContent),
    ).toEqual(["Schedule", "Start work", "Cancel order"]);
    await userEvent.click(within(step).getByRole("button", { name: "Start work" }));
    expect(await within(step).findByRole("button", { name: "Complete" })).toBeInTheDocument();
    expect(requests(fetchMock, ORDER_PATH, "PATCH")[0]?.body).toEqual({ status: "in_progress" });
  });

  it("completes with downtime and costs", async () => {
    const fetchMock = api({ ...DETAIL, status: "in_progress" });
    renderApp(ORDER_PATH);
    await userEvent.click(await screen.findByRole("button", { name: "Complete" }));
    await userEvent.type(screen.getByLabelText("Downtime (hours)"), "4.5");
    await userEvent.type(screen.getByLabelText("Labor cost (USD)"), "1200");
    await userEvent.click(screen.getByRole("button", { name: "Complete order" }));
    expect(await screen.findByText(/can no longer change/)).toBeInTheDocument();
    expect(requests(fetchMock, ORDER_PATH, "PATCH")[0]?.body).toEqual({
      status: "completed",
      downtime_hours: "4.5",
      labor_cost: "1200",
    });
  });

  it("asks before cancelling, and can be kept", async () => {
    const fetchMock = api(DETAIL);
    renderApp(ORDER_PATH);
    await userEvent.click(await screen.findByRole("button", { name: "Cancel order" }));
    const confirm = screen.getByRole("alertdialog");
    expect(confirm).toHaveTextContent("cannot be reopened");
    expect(within(confirm).getByRole("button", { name: "Keep it" })).toHaveFocus();
    await userEvent.click(within(confirm).getByRole("button", { name: "Keep it" }));
    expect(requests(fetchMock, ORDER_PATH, "PATCH")).toHaveLength(0);
    await userEvent.click(screen.getByRole("button", { name: "Cancel order" }));
    await userEvent.click(screen.getByRole("button", { name: "Yes, cancel the order" }));
    expect(await screen.findByText(/cancelled and can no longer change/)).toBeInTheDocument();
    expect(requests(fetchMock, ORDER_PATH, "PATCH")[0]?.body).toEqual({ status: "cancelled" });
  });

  it("shows the API's rule message", async () => {
    mockApi({
      "GET /auth/me": { status: 200, body: ADMIN },
      [`GET ${ORDER_PATH}`]: { status: 200, body: DETAIL },
      [`PATCH ${ORDER_PATH}`]: {
        status: 422,
        body: { detail: "An order cannot go from open to scheduled; allowed: none" },
      },
    });
    renderApp(ORDER_PATH);
    await userEvent.click(await screen.findByRole("button", { name: "Schedule" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("cannot go from open to scheduled");
  });

  it("is read-only for the viewer, with costs hidden", async () => {
    mockApi({
      "GET /auth/me": { status: 200, body: VIEWER },
      [`GET ${ORDER_PATH}`]: { status: 200, body: { ...DETAIL, costs_restricted: true } },
    });
    renderApp(ORDER_PATH);
    expect(await screen.findByText("Needs costs:read")).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Next step" })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Edit" })).not.toBeInTheDocument();
  });
});

describe("order form", () => {
  const OPTIONS = {
    status: 200,
    body: {
      items: [{ code: "SIM-PSV-03-ME1", name: "Main engine 1" }],
      total: 1,
      page: 1,
      page_size: 200,
      pages: 1,
    },
  };

  it("needs a failure mode for a corrective order, and opens the order", async () => {
    const fetchMock = mockApi({
      "GET /auth/me": { status: 200, body: ADMIN },
      "GET /equipment": OPTIONS,
      "POST /maintenance/orders": { status: 201, body: { ...DETAIL, code: "SIM-MO-A00002" } },
      "GET /maintenance/orders/SIM-MO-A00002": {
        status: 200,
        body: { ...DETAIL, code: "SIM-MO-A00002" },
      },
    });
    renderApp("/maintenance/new?equipment_code=SIM-PSV-03-ME1");
    await screen.findByRole("option", { name: /SIM-PSV-03-ME1/ });
    expect(screen.getByLabelText("Equipment")).toHaveValue("SIM-PSV-03-ME1");
    await userEvent.type(screen.getByLabelText("Title"), "Replace fuel injector");
    await userEvent.click(screen.getByRole("button", { name: "Open order" }));
    expect(screen.getByLabelText("Failure mode")).toHaveAccessibleDescription(
      "A corrective order says what failed.",
    );
    await userEvent.type(screen.getByLabelText("Failure mode"), "Fuel injector failure");
    await userEvent.click(screen.getByRole("button", { name: "Open order" }));
    expect(await screen.findByText("SIM-MO-A00002")).toBeInTheDocument();
    expect(requests(fetchMock, "/maintenance/orders", "POST")[0]?.body).toEqual({
      equipment_code: "SIM-PSV-03-ME1",
      maintenance_type: "CORRECTIVE",
      priority: "medium",
      title: "Replace fuel injector",
      description: null,
      failure_mode: "Fuel injector failure",
      due_date: null,
    });
  });

  it("hides the failure mode for other types", async () => {
    mockApi({ "GET /auth/me": { status: 200, body: ADMIN }, "GET /equipment": OPTIONS });
    renderApp("/maintenance/new");
    await userEvent.selectOptions(await screen.findByLabelText("Type"), "INSPECTION");
    expect(screen.queryByLabelText("Failure mode")).not.toBeInTheDocument();
  });

  it("keeps the viewer out", async () => {
    mockApi({ "GET /auth/me": { status: 200, body: VIEWER } });
    renderApp("/maintenance/new");
    expect(await screen.findByRole("heading", { name: "No access" })).toBeInTheDocument();
  });
});

describe("reliability", () => {
  it("shows fleet MTBF and MTTR and the items with most failures", async () => {
    const fetchMock = mockApi({
      "GET /auth/me": { status: 200, body: VIEWER },
      "GET /maintenance/reliability": { status: 200, body: RELIABILITY },
      "GET /vessels": empty,
    });
    renderApp("/maintenance/reliability?from=2025-12&to=2026-11");
    const fleet = await screen.findByRole("region", { name: "Fleet reliability" });
    expect(within(fleet).getByText("9,410.1")).toBeInTheDocument();
    expect(within(fleet).getByText(/423,454.5 run hours ÷ 45 failures/)).toBeInTheDocument();
    const table = screen.getByRole("table", { name: "Reliability by equipment" });
    expect(within(table).getByRole("link", { name: "SIM-PSV-03-ME1" })).toBeInTheDocument();
    const [params] = requests(fetchMock, "/maintenance/reliability").map((r) => r.params);
    expect(params?.get("start")).toBe("2025-12-01");
    expect(params?.get("end")).toBe("2026-12-01");
  });
});

describe("order form rules", () => {
  it("checks title, failure mode and due date", () => {
    const form = { ...emptyForm("X"), title: "ab", due_date: "2026-01-01" };
    expect(Object.keys(validate(form, true, "2026-06-01")).sort()).toEqual([
      "due_date",
      "failure_mode",
      "title",
    ]);
  });

  it("sends only what changed when editing, never the equipment or type", () => {
    const original = { ...emptyForm("X"), title: "Old title", failure_mode: "Leak" };
    expect(toBody({ ...original, priority: "critical" }, original)).toEqual({
      priority: "critical",
    });
  });
});
