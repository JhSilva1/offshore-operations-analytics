import { describe, expect, it } from "vitest";

import {
  formatDecimal,
  formatSignedPercent,
  formatUsdCompact,
  lastDay,
} from "../src/features/dashboard/format.ts";
import { defaultRange, rangeProblem, toApiPeriod } from "../src/features/dashboard/period.ts";

describe("number formats", () => {
  it.each([
    ["168742730.14", "168,742,730.14"],
    ["61253.008", "61,253.008"],
    ["-0.34", "-0.34"],
    ["999", "999"],
    ["-1234567", "-1,234,567"],
  ])("%s -> %s keeps the API's decimals", (value, expected) => {
    expect(formatDecimal(value)).toBe(expected);
  });

  it("shows a missing value as a dash", () => {
    expect(formatDecimal(null)).toBe("—");
  });

  it("marks over-budget variance with a plus sign", () => {
    expect(formatSignedPercent("1.25")).toBe("+1.25%");
    expect(formatSignedPercent("-0.34")).toBe("-0.34%");
  });

  it("writes large amounts in short form", () => {
    expect(formatUsdCompact("168742730.14")).toBe("$168.7M");
  });
});

describe("dashboard period", () => {
  it("defaults to the last 12 complete months, like the API", () => {
    expect(defaultRange(new Date("2026-12-16T12:00:00Z"))).toEqual({
      from: "2025-12",
      to: "2026-11",
    });
    expect(defaultRange(new Date("2026-01-05T12:00:00Z"))).toEqual({
      from: "2025-01",
      to: "2025-12",
    });
  });

  it("turns whole months into an exclusive end date", () => {
    expect(toApiPeriod({ from: "2025-12", to: "2026-11" })).toEqual({
      start: "2025-12-01",
      end: "2026-12-01",
    });
    expect(lastDay("2026-03-01")).toBe("2026-02-28");
  });

  it("refuses backwards ranges and periods over 5 years", () => {
    expect(rangeProblem({ from: "2026-05", to: "2026-04" })).toMatch(/before/);
    expect(rangeProblem({ from: "2021-01", to: "2025-12" })).toBeNull();
    expect(rangeProblem({ from: "2021-01", to: "2026-01" })).toMatch(/5 years/);
  });
});
