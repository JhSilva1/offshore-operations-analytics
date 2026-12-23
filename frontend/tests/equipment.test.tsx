import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeAll, describe, expect, it } from "vitest";

import type {
  AnomalySeries,
  Equipment,
  EquipmentDetail,
  ReadingSeries,
} from "../src/features/equipment/model.ts";
import { flagOf, windowBounds } from "../src/features/equipment/model.ts";
import { ADMIN, VIEWER, mockApi, renderApp, requests } from "./helpers.tsx";

const PUMP: Equipment = {
  code: "SIM-PSV-03-PMP-01",
  name: "Ballast pump 1",
  vessel_code: "SIM-PSV-03",
  equipment_type: "PUMP",
  manufacturer: "Fictional Pumps Ltd",
  criticality: "high",
  status: "degraded",
  operating_hours: "18250.5",
  installed_on: "2019-03-01",
  last_maintenance_at: "2026-09-10T08:00:00Z",
  next_maintenance_due_at: "2026-01-10T08:00:00Z",
};

const RANGES = {
  temperature_min_c: "20.0",
  temperature_max_c: "70.0",
  pressure_min_bar: "2.0",
  pressure_max_bar: "10.0",
  vibration_max_mm_s: "7.1",
  maintenance_interval_hours: 2000,
};

const DETAIL: EquipmentDetail = {
  ...PUMP,
  vessel_name: "Silver Heron",
  equipment_type_name: "Centrifugal pump",
  normal_ranges: RANGES,
  latest_reading: {
    recorded_at: "2026-11-30T06:00:00Z",
    temperature_c: "74.2",
    pressure_bar: "6.1",
    vibration_mm_s: "3.2",
    operating_hours: "18250.5",
    flags: { temperature: "high", pressure: "ok", vibration: "ok" },
  },
  health: "warning",
  open_maintenance_orders: 1,
  anomalies_last_30_days: 1,
};

const SERIES: ReadingSeries = {
  equipment_code: PUMP.code,
  start: "2026-10-31T06:00:01Z",
  end: "2026-11-30T06:00:01Z",
  normal_ranges: RANGES,
  truncated: false,
  readings: [
    {
      recorded_at: "2026-11-29T06:00:00Z",
      temperature_c: "65.0",
      pressure_bar: "6.0",
      vibration_mm_s: "3.0",
      operating_hours: "18226.5",
    },
    {
      recorded_at: "2026-11-30T06:00:00Z",
      temperature_c: "74.2",
      pressure_bar: "6.1",
      vibration_mm_s: "3.2",
      operating_hours: "18250.5",
    },
  ],
};

const FLAGS: AnomalySeries = {
  equipment_code: PUMP.code,
  start: SERIES.start,
  end: SERIES.end,
  detector_version: "robust-z-1",
  truncated: false,
  anomalies: [
    {
      recorded_at: "2026-11-30T06:00:00Z",
      kind: "drift",
      sensor: "temperature",
      value: "74.20",
      baseline: "61.50",
      score: "2.10",
    },
  ],
};

const page = (items: Equipment[], total = items.length) => ({
  status: 200,
  body: { items, total, page: 1, page_size: 25, pages: 1 },
});

describe("equipment list", () => {
  it("lists equipment with links, status and past-due maintenance", async () => {
    mockApi({
      "GET /auth/me": { status: 200, body: ADMIN },
      "GET /equipment": page([PUMP]),
      "GET /vessels": page([]),
    });
    renderApp("/equipment");
    const table = await screen.findByRole("table", { name: /Equipment/ });
    expect(within(table).getByRole("link", { name: PUMP.code })).toHaveAttribute(
      "href",
      `/equipment/${PUMP.code}`,
    );
    expect(within(table).getByRole("link", { name: "SIM-PSV-03" })).toHaveAttribute(
      "href",
      "/fleet/SIM-PSV-03",
    );
    expect(within(table).getByText("Degraded")).toBeInTheDocument();
    expect(within(table).getByText("Past due")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Export CSV" })).toBeInTheDocument();
  });

  it("filters by vessel from the address and by criticality", async () => {
    const fetchMock = mockApi({
      "GET /auth/me": { status: 200, body: VIEWER },
      "GET /equipment": page([PUMP]),
      "GET /vessels": page([]),
    });
    renderApp("/equipment?vessel_code=SIM-PSV-03");
    await screen.findByRole("table", { name: /Equipment/ });
    expect(requests(fetchMock, "/equipment")[0]?.params.get("vessel_code")).toBe("SIM-PSV-03");
    await userEvent.selectOptions(screen.getByLabelText("Criticality"), "critical");
    await waitFor(() =>
      expect(requests(fetchMock, "/equipment").at(-1)?.params.get("criticality")).toBe("critical"),
    );
    expect(screen.queryByRole("link", { name: "Export CSV" })).not.toBeInTheDocument();
  });
});

describe("equipment detail", () => {
  beforeAll(async () => {
    await import("../src/features/equipment/EquipmentDetailPage.tsx");
  });

  it("explains the health and asks for the 30 days up to the latest reading", async () => {
    const fetchMock = mockApi({
      "GET /auth/me": { status: 200, body: VIEWER },
      [`GET /equipment/${PUMP.code}`]: { status: 200, body: DETAIL },
      [`GET /equipment/${PUMP.code}/readings`]: { status: 200, body: SERIES },
      [`GET /equipment/${PUMP.code}/anomalies`]: { status: 200, body: FLAGS },
    });
    renderApp(`/equipment/${PUMP.code}`);
    expect(
      await screen.findByRole("heading", { name: "Ballast pump 1", level: 1 }),
    ).toBeInTheDocument();
    expect(screen.getByText(/Warning:/)).toHaveTextContent("temperature above range");
    expect(screen.getByText("74.2 °C")).toBeInTheDocument();
    expect(await screen.findByText(/1 of 2 readings outside/)).toBeInTheDocument();
    const [first] = requests(fetchMock, `/equipment/${PUMP.code}/readings`);
    expect(first?.params.get("end")).toBe("2026-11-30T06:00:01.000Z");
    expect(first?.params.get("start")).toBe("2026-10-31T06:00:01.000Z");
    const table = screen.getByRole("table", { name: /Sensor readings/ });
    expect(within(table).getAllByRole("row")[1]).toHaveTextContent("Above range");
  });

  it("marks the readings the anomaly detection flagged, for the same window", async () => {
    const fetchMock = mockApi({
      "GET /auth/me": { status: 200, body: VIEWER },
      [`GET /equipment/${PUMP.code}`]: { status: 200, body: DETAIL },
      [`GET /equipment/${PUMP.code}/readings`]: { status: 200, body: SERIES },
      [`GET /equipment/${PUMP.code}/anomalies`]: { status: 200, body: FLAGS },
    });
    renderApp(`/equipment/${PUMP.code}`);
    expect(
      await screen.findByText("Anomaly detection: 1 reading flagged in the last 30 days"),
    ).toBeInTheDocument();
    expect(await screen.findByText(/1 flagged by anomaly detection/)).toBeInTheDocument();
    const table = screen.getByRole("table", { name: /Sensor readings/ });
    const rows = within(table).getAllByRole("row");
    expect(rows[1]).toHaveTextContent("Drift · temperature"); // newest first
    expect(rows[2]).toHaveTextContent("—");
    const [flags] = requests(fetchMock, `/equipment/${PUMP.code}/anomalies`);
    const [readings] = requests(fetchMock, `/equipment/${PUMP.code}/readings`);
    expect(flags?.params.get("start")).toBe(readings?.params.get("start"));
    expect(flags?.params.get("end")).toBe(readings?.params.get("end"));
  });

  it("still shows the readings when the anomaly flags fail", async () => {
    mockApi({
      "GET /auth/me": { status: 200, body: VIEWER },
      [`GET /equipment/${PUMP.code}`]: {
        status: 200,
        body: { ...DETAIL, anomalies_last_30_days: 0 },
      },
      [`GET /equipment/${PUMP.code}/readings`]: { status: 200, body: SERIES },
      [`GET /equipment/${PUMP.code}/anomalies`]: {
        status: 500,
        body: { detail: "Boom" },
      },
    });
    renderApp(`/equipment/${PUMP.code}`);
    expect(
      await screen.findByText("Anomaly detection: no reading flagged in the last 30 days"),
    ).toBeInTheDocument();
    expect(await screen.findByText(/Anomaly flags could not be loaded/)).toBeInTheDocument();
    expect(screen.getByRole("table", { name: /Sensor readings/ })).toBeInTheDocument();
  });

  it("changes the reading window", async () => {
    const fetchMock = mockApi({
      "GET /auth/me": { status: 200, body: VIEWER },
      [`GET /equipment/${PUMP.code}`]: { status: 200, body: DETAIL },
      [`GET /equipment/${PUMP.code}/readings`]: { status: 200, body: SERIES },
    });
    renderApp(`/equipment/${PUMP.code}`);
    await userEvent.click(await screen.findByRole("button", { name: "7 days" }));
    expect(screen.getByRole("button", { name: "7 days" })).toHaveAttribute("aria-pressed", "true");
    await waitFor(() =>
      expect(
        requests(fetchMock, `/equipment/${PUMP.code}/readings`).at(-1)?.params.get("start"),
      ).toBe("2026-11-23T06:00:01.000Z"),
    );
  });

  it("says when there are no readings", async () => {
    mockApi({
      "GET /auth/me": { status: 200, body: VIEWER },
      [`GET /equipment/${PUMP.code}`]: {
        status: 200,
        body: { ...DETAIL, latest_reading: null, health: "no_data" },
      },
    });
    renderApp(`/equipment/${PUMP.code}`);
    expect(await screen.findByText("No readings for this equipment yet")).toBeInTheDocument();
    expect(screen.getByText("No readings yet")).toBeInTheDocument();
  });

  it("shows the API's message for an unknown code", async () => {
    mockApi({
      "GET /auth/me": { status: 200, body: VIEWER },
      "GET /equipment/SIM-XX": {
        status: 404,
        body: { detail: "Equipment SIM-XX not found" },
      },
    });
    renderApp("/equipment/SIM-XX");
    expect(await screen.findByRole("alert")).toHaveTextContent("Equipment SIM-XX not found");
  });
});

describe("range checks", () => {
  it("follows the API's rule: below min is low, above max is high, vibration has no minimum", () => {
    expect(flagOf("19.9", { min: "20.0", max: "70.0" })).toBe("low");
    expect(flagOf("70.0", { min: "20.0", max: "70.0" })).toBe("ok");
    expect(flagOf("70.1", { min: "20.0", max: "70.0" })).toBe("high");
    expect(flagOf("0", { min: null, max: "7.1" })).toBe("ok");
  });

  it("ends a window just after the latest reading", () => {
    expect(windowBounds("2026-11-30T06:00:00Z", 7)).toEqual({
      start: "2026-11-23T06:00:01.000Z",
      end: "2026-11-30T06:00:01.000Z",
    });
  });
});
