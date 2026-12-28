import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import type { AuditEntry } from "../src/features/audit/api.ts";
import { ADMIN, VIEWER, mockApi, renderApp, requests } from "./helpers.tsx";

const AUDITOR = { ...ADMIN, permissions: [...ADMIN.permissions, "audit:read"] };

const ENTRIES: AuditEntry[] = [
  {
    id: 3,
    occurred_at: "2026-11-05T18:30:00Z",
    action: "LOGIN_FAILED",
    user_email: null,
    user_name: null,
    entity_type: "user",
    entity_id: null,
    entity_label: null,
    ip_address: "10.0.0.9",
    user_agent: null,
    changes: { email: "someone@example.com" },
  },
  {
    id: 1,
    occurred_at: "2026-11-02T10:00:00Z",
    action: "UPDATE",
    user_email: "demo.manager@ooad.example",
    user_name: "Demo Operations Manager",
    entity_type: "vessel",
    entity_id: 4,
    entity_label: "SIM-PSV-01",
    ip_address: "10.0.0.5",
    user_agent: null,
    changes: { status: { before: "operating", after: "maintenance" } },
  },
];

const FACETS = {
  status: 200,
  body: { actions: ["LOGIN", "LOGIN_FAILED", "UPDATE"], entity_types: ["user", "vessel"] },
};

describe("audit log page", () => {
  it("lists entries with readable actions, entity links and details", async () => {
    const fetchMock = mockApi({
      "GET /auth/me": { status: 200, body: AUDITOR },
      "GET /audit": {
        status: 200,
        body: { items: ENTRIES, total: 2, page: 1, page_size: 50, pages: 1 },
      },
      "GET /audit/facets": FACETS,
    });
    renderApp("/audit");
    const table = await screen.findByRole("table", { name: "Audit log, latest first" });
    expect(within(table).getByText("Failed sign-in")).toBeInTheDocument();
    expect(within(table).getByText("No user")).toBeInTheDocument();
    expect(within(table).getByRole("link", { name: "SIM-PSV-01" })).toHaveAttribute(
      "href",
      "/fleet/SIM-PSV-01",
    );
    await userEvent.click(within(table).getAllByText("1 field")[0]!);
    expect(within(table).getByText(/"after": "maintenance"/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Export CSV" })).toBeInTheDocument();

    await userEvent.selectOptions(screen.getByLabelText("Action"), "LOGIN_FAILED");
    expect(requests(fetchMock, "/audit").at(-1)?.params.get("action")).toBe("LOGIN_FAILED");
  });

  it("stops a backwards date range before asking the API", async () => {
    mockApi({
      "GET /auth/me": { status: 200, body: AUDITOR },
      "GET /audit": {
        status: 200,
        body: { items: [], total: 0, page: 1, page_size: 50, pages: 0 },
      },
      "GET /audit/facets": FACETS,
    });
    renderApp("/audit?start=2026-11-05&end=2026-11-01");
    expect(await screen.findByRole("alert")).toHaveTextContent("end date is before");
  });

  it("is hidden from roles without audit:read", async () => {
    mockApi({ "GET /auth/me": { status: 200, body: VIEWER } });
    renderApp("/audit");
    expect(await screen.findByText(/audit:read/)).toBeInTheDocument();
    const nav = screen.getByRole("navigation", { name: "Main" });
    expect(within(nav).queryByRole("link", { name: "Audit log" })).not.toBeInTheDocument();
  });
});
