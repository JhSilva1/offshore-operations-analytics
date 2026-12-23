import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { ADMIN, mockApi, renderApp } from "./helpers.tsx";

const SIGNED_OUT = { status: 401, body: { detail: "Not authenticated" } };

async function signIn(password = "demo password 2026") {
  const user = userEvent.setup();
  await user.type(await screen.findByLabelText("E-mail"), ADMIN.email);
  await user.type(screen.getByLabelText("Password"), password);
  await user.click(screen.getByRole("button", { name: "Sign in" }));
}

describe("sign-in", () => {
  it("sends a signed-out visitor to the sign-in page", async () => {
    mockApi({ "GET /auth/me": SIGNED_OUT });
    renderApp("/fleet");
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeInTheDocument();
    expect(screen.getByText("Sign in to continue.")).toBeInTheDocument();
  });

  it("signs in and returns to the page that was asked for", async () => {
    const fetchMock = mockApi({
      "GET /auth/me": SIGNED_OUT,
      "POST /auth/login": {
        status: 200,
        body: { user: ADMIN, expires_at: "2026-12-16T22:00:00Z" },
      },
    });
    renderApp("/fuel");
    await signIn();
    // The fuel page is loaded on demand; under a full test run on Windows that can pass 5 s.
    expect(
      await screen.findByRole("heading", { name: "Fuel", level: 1 }, { timeout: 12_000 }),
    ).toBeInTheDocument();
    expect(screen.getByText("Demo Administrator")).toBeInTheDocument();
    const login = fetchMock.mock.calls.find(([, init]) => init?.method === "POST");
    expect(JSON.parse(String(login?.[1]?.body))).toEqual({
      email: ADMIN.email,
      password: "demo password 2026",
    });
  });

  it("explains a wrong password and the lockout", async () => {
    mockApi({
      "GET /auth/me": SIGNED_OUT,
      "POST /auth/login": { status: 401, body: { detail: "Invalid email or password" } },
    });
    renderApp("/login");
    await signIn("wrong password");
    expect(await screen.findByRole("alert")).toHaveTextContent("locked for 15 minutes");
  });

  it("asks to wait after too many attempts", async () => {
    mockApi({
      "GET /auth/me": SIGNED_OUT,
      "POST /auth/login": { status: 429, body: { detail: "Rate limit exceeded" } },
    });
    renderApp("/login");
    await signIn();
    expect(await screen.findByRole("alert")).toHaveTextContent("Wait one minute");
  });

  it("fills the e-mail from the demo account list", async () => {
    mockApi({ "GET /auth/me": SIGNED_OUT });
    renderApp("/login");
    const demo = await screen.findByRole("region", { name: "Demo accounts" });
    await userEvent.click(within(demo).getByRole("button", { name: /Viewer/ }));
    expect(screen.getByLabelText("E-mail")).toHaveValue("demo.viewer@ooad.example");
  });

  it("signs out", async () => {
    let signedIn = true;
    mockApi({
      "GET /auth/me": () => (signedIn ? { status: 200, body: ADMIN } : SIGNED_OUT),
      "POST /auth/logout": () => {
        signedIn = false;
        return { status: 204 };
      },
    });
    renderApp("/");
    await userEvent.click(await screen.findByRole("button", { name: "Sign out" }));
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeInTheDocument();
  });

  it("shows an error, not the sign-in page, when the API is down", async () => {
    mockApi({ "GET /auth/me": { status: 503, body: { detail: "Database unavailable" } } });
    renderApp("/");
    expect(await screen.findByRole("alert")).toHaveTextContent("Server error");
  });
});
