import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import type { Vessel, VesselDetail } from "../src/features/fleet/model.ts";
import { ADMIN, VIEWER, mockApi, renderApp, requests } from "./helpers.tsx";

const PETREL: Vessel = {
  code: "SIM-PSV-01",
  name: "Austral Petrel",
  vessel_type: "PSV",
  status: "operating",
  is_active: true,
  deadweight_t: "4200.00",
  deck_area_m2: "850.00",
  fuel_capacity_m3: "950.00",
  crew_capacity: 22,
  build_year: 2014,
  home_port: "Base Alfa (fictitious)",
  updated_at: "2026-12-10T12:00:00Z",
};
const GANNET: Vessel = {
  ...PETREL,
  code: "SIM-AHTS-01",
  name: "Boreal Gannet",
  vessel_type: "AHTS",
  status: "standby",
};

const DETAIL: VesselDetail = {
  ...PETREL,
  vessel_type_name: "Platform Supply Vessel",
  equipment_count: 6,
  open_maintenance_orders: 2,
  current_mission: {
    code: "SIM-MS-0142",
    mission_type: "SUPPLY",
    started_at: "2026-12-14T08:00:00Z",
    planned_end: "2026-12-20T18:00:00Z",
  },
};

const page = (items: Vessel[], total = items.length) => ({
  status: 200,
  body: { items, total, page: 1, page_size: 25, pages: Math.ceil(total / 25) },
});

describe("fleet list", () => {
  it("lists vessels and offers export and creation only to the right roles", async () => {
    const fetchMock = mockApi({
      "GET /auth/me": { status: 200, body: ADMIN },
      "GET /vessels": page([GANNET, PETREL]),
    });
    renderApp("/fleet");
    const table = await screen.findByRole("table", { name: /Vessels/ });
    expect(within(table).getByRole("link", { name: "SIM-PSV-01" })).toHaveAttribute(
      "href",
      "/fleet/SIM-PSV-01",
    );
    expect(within(table).getByText("Standby")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Export CSV" })).toHaveAttribute(
      "href",
      "/api/v1/vessels/export.csv?sort=code",
    );
    expect(screen.getByRole("link", { name: "New vessel" })).toBeInTheDocument();
    const [first] = requests(fetchMock, "/vessels");
    expect(first?.params.get("page_size")).toBe("25");
    expect(first?.params.get("sort")).toBe("code");
  });

  it("hides export and creation from the viewer", async () => {
    mockApi({ "GET /auth/me": { status: 200, body: VIEWER }, "GET /vessels": page([PETREL]) });
    renderApp("/fleet");
    await screen.findByRole("table", { name: /Vessels/ });
    expect(screen.queryByRole("link", { name: "Export CSV" })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "New vessel" })).not.toBeInTheDocument();
  });

  it("filters by type and by text, and sorts on the server", async () => {
    const fetchMock = mockApi({
      "GET /auth/me": { status: 200, body: ADMIN },
      "GET /vessels": page([PETREL]),
    });
    renderApp("/fleet");
    await userEvent.selectOptions(await screen.findByLabelText("Type"), "AHTS");
    await userEvent.type(screen.getByLabelText("Code or name"), "Gannet");
    await screen.findByText("SIM-PSV-01");
    await waitFor(() =>
      expect(requests(fetchMock, "/vessels").at(-1)?.params.get("search")).toBe("Gannet"),
    );
    expect(requests(fetchMock, "/vessels").at(-1)?.params.get("vessel_type")).toBe("AHTS");
    await userEvent.click(screen.getByRole("button", { name: "Built" }));
    await waitFor(() =>
      expect(requests(fetchMock, "/vessels").at(-1)?.params.get("sort")).toBe("build_year"),
    );
    await userEvent.click(screen.getByRole("button", { name: /Built/ }));
    await waitFor(() =>
      expect(requests(fetchMock, "/vessels").at(-1)?.params.get("sort")).toBe("-build_year"),
    );
  });

  it("pages through long lists", async () => {
    const fetchMock = mockApi({
      "GET /auth/me": { status: 200, body: ADMIN },
      "GET /vessels": page([PETREL], 30),
    });
    renderApp("/fleet");
    expect(await screen.findByText("1–25 of 30")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /Next/ }));
    await waitFor(() =>
      expect(requests(fetchMock, "/vessels").at(-1)?.params.get("page")).toBe("2"),
    );
  });

  it("says when nothing matches", async () => {
    mockApi({ "GET /auth/me": { status: 200, body: ADMIN }, "GET /vessels": page([]) });
    renderApp("/fleet?status=dry_dock");
    expect(await screen.findByText("No vessel matches these filters")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Clear filters" })).toBeInTheDocument();
  });
});

describe("vessel detail", () => {
  it("shows the mission, counts and links", async () => {
    mockApi({
      "GET /auth/me": { status: 200, body: ADMIN },
      "GET /vessels/SIM-PSV-01": { status: 200, body: DETAIL },
    });
    renderApp("/fleet/SIM-PSV-01");
    expect(
      await screen.findByRole("heading", { name: "Austral Petrel", level: 1 }),
    ).toBeInTheDocument();
    expect(screen.getByText("SIM-MS-0142")).toBeInTheDocument();
    expect(screen.getByText("4,200.00 t")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "See the equipment" })).toHaveAttribute(
      "href",
      "/equipment?vessel_code=SIM-PSV-01",
    );
    expect(screen.getByRole("link", { name: "Edit" })).toHaveAttribute(
      "href",
      "/fleet/SIM-PSV-01/edit",
    );
  });

  it("has no edit button for the viewer", async () => {
    mockApi({
      "GET /auth/me": { status: 200, body: VIEWER },
      "GET /vessels/SIM-PSV-01": { status: 200, body: { ...DETAIL, current_mission: null } },
    });
    renderApp("/fleet/SIM-PSV-01");
    expect(await screen.findByText("Not on a mission")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Edit" })).not.toBeInTheDocument();
  });

  it("explains an unknown code", async () => {
    mockApi({
      "GET /auth/me": { status: 200, body: ADMIN },
      "GET /vessels/SIM-XX-99": { status: 404, body: { detail: "Vessel SIM-XX-99 not found" } },
    });
    renderApp("/fleet/SIM-XX-99");
    expect(await screen.findByRole("alert")).toHaveTextContent("Vessel SIM-XX-99 not found");
  });
});

describe("vessel form", () => {
  async function fill(values: Record<string, string>) {
    for (const [label, value] of Object.entries(values)) {
      const input = screen.getByLabelText(label);
      await userEvent.clear(input);
      await userEvent.type(input, value);
    }
  }

  it("checks the fields before sending", async () => {
    const fetchMock = mockApi({ "GET /auth/me": { status: 200, body: ADMIN } });
    renderApp("/fleet/new");
    await userEvent.click(await screen.findByRole("button", { name: "Create vessel" }));
    expect(screen.getByLabelText("Code")).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByLabelText("Build year")).toHaveAccessibleDescription(
      "A year from 1980 to 2030.",
    );
    expect(requests(fetchMock, "/vessels", "POST")).toHaveLength(0);
  });

  it("creates a vessel and opens it", async () => {
    const fetchMock = mockApi({
      "GET /auth/me": { status: 200, body: ADMIN },
      "POST /vessels": { status: 201, body: { ...DETAIL, code: "SIM-PSV-11", name: "Tidal Tern" } },
      // The detail page asks the API again after opening; without this the answer is a 404.
      "GET /vessels/SIM-PSV-11": {
        status: 200,
        body: { ...DETAIL, code: "SIM-PSV-11", name: "Tidal Tern" },
      },
    });
    renderApp("/fleet/new");
    await screen.findByRole("heading", { name: "New vessel" });
    await fill({
      Code: "SIM-PSV-11",
      Name: "Tidal Tern",
      "Deadweight (t)": "4100",
      "Fuel capacity (m³)": "900.5",
      "Crew capacity": "20",
      "Build year": "2018",
      "Home port": "Base Beta (fictitious)",
    });
    await userEvent.click(screen.getByRole("button", { name: "Create vessel" }));
    expect(
      await screen.findByRole("heading", { name: "Tidal Tern", level: 1 }),
    ).toBeInTheDocument();
    expect(requests(fetchMock, "/vessels", "POST")[0]?.body).toEqual({
      code: "SIM-PSV-11",
      name: "Tidal Tern",
      vessel_type: "PSV",
      status: "standby",
      deadweight_t: "4100",
      deck_area_m2: null,
      fuel_capacity_m3: "900.5",
      crew_capacity: 20,
      build_year: 2018,
      home_port: "Base Beta (fictitious)",
    });
  });

  it("shows the API's message for a code already used", async () => {
    mockApi({
      "GET /auth/me": { status: 200, body: ADMIN },
      "POST /vessels": { status: 409, body: { detail: "Vessel SIM-PSV-01 already exists" } },
    });
    renderApp("/fleet/new");
    await screen.findByRole("heading", { name: "New vessel" });
    await fill({
      Code: "SIM-PSV-01",
      Name: "Copy",
      "Deadweight (t)": "1",
      "Fuel capacity (m³)": "1",
      "Crew capacity": "1",
      "Build year": "2000",
      "Home port": "Base",
    });
    await userEvent.click(screen.getByRole("button", { name: "Create vessel" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Vessel SIM-PSV-01 already exists");
  });

  it("sends only the changed fields when editing", async () => {
    let saved = DETAIL;
    const fetchMock = mockApi({
      "GET /auth/me": { status: 200, body: ADMIN },
      "GET /vessels/SIM-PSV-01": () => ({ status: 200, body: saved }),
      "PATCH /vessels/SIM-PSV-01": () => {
        saved = { ...DETAIL, status: "maintenance" };
        return { status: 200, body: saved };
      },
    });
    renderApp("/fleet/SIM-PSV-01/edit");
    await userEvent.selectOptions(await screen.findByLabelText("Status"), "maintenance");
    await userEvent.click(screen.getByRole("button", { name: "Save changes" }));
    await screen.findByRole("link", { name: "Edit" }); // back on the detail page
    expect(screen.getByText("In maintenance")).toBeInTheDocument();
    expect(requests(fetchMock, "/vessels/SIM-PSV-01", "PATCH")[0]?.body).toEqual({
      status: "maintenance",
    });
  });

  it("puts the API's field errors next to the fields", async () => {
    mockApi({
      "GET /auth/me": { status: 200, body: ADMIN },
      "GET /vessels/SIM-PSV-01": { status: 200, body: DETAIL },
      "PATCH /vessels/SIM-PSV-01": {
        status: 422,
        body: {
          detail: [{ loc: ["body", "name"], msg: "String should have at most 100 characters" }],
        },
      },
    });
    renderApp("/fleet/SIM-PSV-01/edit");
    await screen.findByRole("button", { name: "Save changes" });
    await fill({ Name: "Renamed" });
    await userEvent.click(screen.getByRole("button", { name: "Save changes" }));
    expect(
      await screen.findByText("String should have at most 100 characters"),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("Name")).toHaveAttribute("aria-invalid", "true");
  });

  it("keeps the viewer out of the form", async () => {
    mockApi({ "GET /auth/me": { status: 200, body: VIEWER } });
    renderApp("/fleet/new");
    expect(await screen.findByRole("heading", { name: "No access" })).toBeInTheDocument();
  });
});
