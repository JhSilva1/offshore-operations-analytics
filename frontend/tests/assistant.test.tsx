import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { AssistantAnswer } from "../src/features/assistant/model.ts";
import { VIEWER, mockApi, renderApp, requests } from "./helpers.tsx";

afterEach(() => vi.unstubAllGlobals());

const ON = { enabled: true, model: "qwen3:4b-instruct", tools: ["get_kpis", "fuel_by_vessel"] };

const ANSWER: AssistantAnswer = {
  notice: "Simulated data for a portfolio project. Figures come from read-only tools.",
  answer: "SIM-AHTS-04 burned the most fuel: 4666.563 m³ from 2025-12-01 to 2026-12-01.",
  citations: [
    {
      tool: "fuel_by_vessel",
      source: "KPI reference queries (analytics/sql/kpi), the same as the dashboard",
      period_start: "2025-12-01",
      period_end: "2026-12-01",
    },
  ],
  tools: [
    {
      name: "fuel_by_vessel",
      arguments: { start: "2025-12-01", end: "2026-12-01" },
      ok: true,
      refused: null,
    },
    { name: "cost_vs_budget", arguments: {}, ok: false, refused: "forbidden" },
  ],
  refused: false,
  refusal_code: null,
  fallback: false,
  unsupported_numbers: [],
  model: "qwen3:4b-instruct",
  seconds: 81.68,
};

describe("assistant page", () => {
  it("asks a question and shows the answer with its source and tools", async () => {
    const user = userEvent.setup();
    const fetchMock = mockApi({
      "GET /auth/me": { status: 200, body: VIEWER },
      "GET /assistant/status": { status: 200, body: ON },
      "POST /assistant/ask": { status: 200, body: ANSWER },
    });
    renderApp("/assistant");
    expect(await screen.findByRole("heading", { name: "Assistant", level: 1 })).toBeInTheDocument();

    await user.type(
      await screen.findByLabelText("Question"),
      "Which vessel burned the most fuel from Dec 2025 to Nov 2026?",
    );
    await user.click(screen.getByRole("button", { name: "Ask" }));

    const card = await screen.findByRole("article", {
      name: "Answer to: Which vessel burned the most fuel from Dec 2025 to Nov 2026?",
    });
    expect(within(card).getByText(/SIM-AHTS-04 burned the most fuel/)).toBeInTheDocument();
    // End is exclusive: the source shows the last day, Nov 30.
    expect(within(card).getByText(/Dec 1, 2025 – Nov 30, 2026/)).toBeInTheDocument();
    expect(within(card).getByText("Fuel by vessel")).toBeInTheDocument();
    expect(within(card).getByText(/refused: your role cannot see this/)).toBeInTheDocument();
    expect(within(card).getByText(/qwen3:4b-instruct · 81.7 s/)).toBeInTheDocument();
    const [sent] = requests(fetchMock, "/assistant/ask", "POST");
    expect(sent?.body).toEqual({
      question: "Which vessel burned the most fuel from Dec 2025 to Nov 2026?",
    });
    expect(screen.getByLabelText("Question")).toHaveValue("");
  });

  it("explains a refusal and a template answer", async () => {
    const user = userEvent.setup();
    mockApi({
      "GET /auth/me": { status: 200, body: VIEWER },
      "GET /assistant/status": { status: 200, body: ON },
      "POST /assistant/ask": (body) =>
        (body as { question: string }).question.startsWith("Close")
          ? {
              status: 200,
              body: {
                ...ANSWER,
                answer: "I can only read the simulated data.",
                citations: [],
                tools: [],
                refused: true,
                refusal_code: "write_request",
                model: null,
                seconds: 0.01,
              },
            }
          : {
              status: 200,
              body: {
                ...ANSWER,
                answer: "I could not word a checked answer, so here are the figures:",
                fallback: true,
                unsupported_numbers: ["97.3"],
              },
            },
    });
    renderApp("/assistant");

    await user.type(await screen.findByLabelText("Question"), "Close all overdue orders");
    await user.click(screen.getByRole("button", { name: "Ask" }));
    expect(await screen.findByText(/Refused before the model/)).toBeInTheDocument();

    await user.type(screen.getByLabelText("Question"), "Utilization?");
    await user.click(screen.getByRole("button", { name: "Ask" }));
    expect(await screen.findByText(/97.3 came from no tool/)).toBeInTheDocument();
    // Newest first.
    const cards = screen.getAllByRole("article");
    expect(cards[0]).toHaveAccessibleName("Answer to: Utilization?");
  });

  it("sends a sample question with one click", async () => {
    const user = userEvent.setup();
    const fetchMock = mockApi({
      "GET /auth/me": { status: 200, body: VIEWER },
      "GET /assistant/status": { status: 200, body: ON },
      "POST /assistant/ask": { status: 200, body: ANSWER },
    });
    renderApp("/assistant");

    await user.click(
      await screen.findByRole("button", { name: "What was fleet utilization in March 2026?" }),
    );

    expect(await screen.findByRole("article")).toBeInTheDocument();
    expect(requests(fetchMock, "/assistant/ask", "POST")[0]?.body).toEqual({
      question: "What was fleet utilization in March 2026?",
    });
  });

  it("says when the assistant is off or the model is down", async () => {
    const user = userEvent.setup();
    mockApi({
      "GET /auth/me": { status: 200, body: VIEWER },
      "GET /assistant/status": { status: 200, body: { enabled: false, model: null, tools: [] } },
      "POST /assistant/ask": {
        status: 503,
        body: { detail: "The assistant is off: LLM_BASE_URL is empty." },
      },
    });
    renderApp("/assistant");

    expect(await screen.findByText("The assistant is off")).toBeInTheDocument();
    await user.type(await screen.findByLabelText("Question"), "KPIs?");
    await user.click(screen.getByRole("button", { name: "Ask" }));
    expect(await screen.findByText("The assistant is not available")).toBeInTheDocument();
    expect(screen.getByText("The assistant is off: LLM_BASE_URL is empty.")).toBeInTheDocument();
  });
});
