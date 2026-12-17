import { useSearchParams } from "react-router";

import { defaultRange, isMonth, rangeProblem, toApiPeriod } from "./period.ts";
import type { MonthRange } from "./period.ts";

/**
 * The report period and vessel kept in the address (?from=2025-12&to=2026-11&vessel=SIM-PSV-03),
 * shared by the dashboard, reliability, fuel and cost pages. Without them: the last 12 complete
 * months and the whole fleet. Other parameters (a list's filters) are kept; the page goes back to 1.
 */
export function usePeriodParams() {
  const [params, setParams] = useSearchParams();
  const fallback = defaultRange(new Date());
  const from = params.get("from");
  const to = params.get("to");
  const range: MonthRange = {
    from: isMonth(from) ? from : fallback.from,
    to: isMonth(to) ? to : fallback.to,
  };
  const vessel = params.get("vessel") || null;

  function update(next: MonthRange, nextVessel: string | null) {
    setParams(
      (current) => {
        const search = new URLSearchParams(current);
        search.set("from", next.from);
        search.set("to", next.to);
        if (nextVessel) search.set("vessel", nextVessel);
        else search.delete("vessel");
        search.delete("page");
        return search;
      },
      { replace: true },
    );
  }

  function reset() {
    setParams(
      (current) => {
        const search = new URLSearchParams(current);
        for (const key of ["from", "to", "vessel", "page"]) search.delete(key);
        return search;
      },
      { replace: true },
    );
  }

  return {
    range,
    vessel,
    period: toApiPeriod(range),
    problem: rangeProblem(range),
    update,
    reset,
  };
}
