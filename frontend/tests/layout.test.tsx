import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { ADMIN, VIEWER, mockApi, renderApp } from "./helpers.tsx";

describe("app layout", () => {
  it("shows every module to the administrator and marks the current page", async () => {
    mockApi({ "GET /auth/me": { status: 200, body: ADMIN } });
    renderApp("/system");
    const nav = await screen.findByRole("navigation", { name: "Main" });
    const links = within(nav)
      .getAllByRole("link")
      .map((link) => link.textContent);
    expect(links).toEqual([
      "Dashboard",
      "Fleet",
      "Missions",
      "Alerts",
      "HSE",
      "Equipment",
      "Maintenance",
      "Fuel",
      "Costs",
      "Assistant",
      "System status",
    ]);
    expect(within(nav).getByRole("link", { name: "System status" })).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(screen.getByRole("heading", { name: "System status", level: 1 })).toBeInTheDocument();
  });

  it("hides costs from the viewer and blocks the page", async () => {
    mockApi({ "GET /auth/me": { status: 200, body: VIEWER } });
    renderApp("/costs");
    const nav = await screen.findByRole("navigation", { name: "Main" });
    expect(within(nav).queryByRole("link", { name: "Costs" })).not.toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "No access", level: 1 })).toBeInTheDocument();
    expect(screen.getByText("costs:read")).toBeInTheDocument();
  });

  it("shows a not-found page for an unknown address", async () => {
    mockApi({ "GET /auth/me": { status: 200, body: ADMIN } });
    renderApp("/nowhere");
    expect(await screen.findByRole("heading", { name: "Page not found" })).toBeInTheDocument();
  });

  it("opens and closes the small-screen menu", async () => {
    mockApi({ "GET /auth/me": { status: 200, body: ADMIN } });
    renderApp("/");
    const button = await screen.findByRole("button", { name: "Open menu" });
    expect(button).toHaveAttribute("aria-expanded", "false");
    await userEvent.click(button);
    expect(screen.getByRole("button", { name: "Close menu" })).toHaveAttribute(
      "aria-expanded",
      "true",
    );
    await userEvent.keyboard("{Escape}");
    expect(screen.getByRole("button", { name: "Open menu" })).toBeInTheDocument();
  });

  it("states that the data is simulated", async () => {
    mockApi({ "GET /auth/me": { status: 200, body: VIEWER } });
    renderApp("/system");
    expect(await screen.findByText("Simulated data")).toBeInTheDocument();
    expect(screen.getByText(/no link to any real/)).toBeInTheDocument();
  });
});
