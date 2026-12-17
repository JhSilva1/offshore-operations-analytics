import { Lock } from "lucide-react";

import type { DashboardKpis, KpiCard } from "../../types/api.ts";
import { formatDecimal, formatSignedPercent, formatUsdCompact } from "./format.ts";

const BETTER: Record<KpiCard["better"], string> = {
  higher: "Higher is better",
  lower: "Lower is better",
  closer_to_zero: "Closer to 0 is better",
};

const UNIT: Record<string, string> = { "%": "%", USD: "USD", m3: "m³", t: "t CO₂", h: "h" };

function headline(card: KpiCard): string {
  if (card.value === null) return "—";
  if (card.key === "total_operating_cost") return formatUsdCompact(card.value);
  if (card.key === "budget_variance") return formatSignedPercent(card.value);
  return formatDecimal(card.value);
}

/** One line of context taken from the reference query's other columns. */
function context(card: KpiCard, data: DashboardKpis): string | null {
  const d = card.details;
  const text = (key: string) =>
    formatDecimal(d[key] === null || d[key] === undefined ? null : String(d[key]));
  switch (card.key) {
    case "fleet_utilization":
      return `${text("mission_hours")} of ${text("available_hours")} vessel-hours on missions`;
    case "total_operating_cost":
      return card.value === null ? null : `${formatDecimal(card.value)} USD`;
    case "budget_variance":
      return data.budget_months_complete
        ? `Actual ${formatUsdCompact(d.actual_usd ?? null)} · budget ${formatUsdCompact(d.budget_usd ?? null)}`
        : "Partial months: compared with whole-month budgets";
    case "fuel_consumption":
      return `${text("fuel_m3_per_operating_hour")} m³ per hour at sea`;
    case "co2_emissions":
      return "Estimate from fuel burned, not a reported figure";
    case "mtbf":
      return `${text("run_hours")} run hours · ${text("failures")} failures`;
    case "mttr":
      return `${text("repairs")} repairs completed`;
    case "maintenance_compliance":
      return `${text("completed_on_time")} of ${text("orders_due")} orders done on time`;
    default:
      return null;
  }
}

function Card({ card, data }: { card: KpiCard; data: DashboardKpis }) {
  const unit = UNIT[card.unit] ?? card.unit;
  const showUnit = card.value !== null && card.unit !== "%" && card.key !== "total_operating_cost";
  return (
    <li className="flex flex-col rounded-lg border border-ocean-800 bg-navy-900 px-4 py-4">
      <h3 className="text-sm text-ink-muted">{card.label}</h3>
      {card.restricted ? (
        <div className="mt-2 flex flex-1 items-center gap-2 text-sm text-ink-muted">
          <Lock aria-hidden="true" className="size-4 text-warn" />
          <span>
            Needs the <code className="font-mono text-ink">costs:read</code> permission
          </span>
        </div>
      ) : (
        <>
          <p className="mt-2 font-mono text-2xl font-semibold text-ink">
            {headline(card)}
            {card.unit === "%" && card.value !== null && card.key !== "budget_variance" && "%"}
            {showUnit && <span className="ml-1 text-sm font-normal text-ink-muted">{unit}</span>}
          </p>
          <p className="mt-1 flex-1 text-xs text-ink-muted">
            {card.value === null ? "No data in this period" : context(card, data)}
          </p>
        </>
      )}
      <p className="mt-3 text-xs text-ink-muted/80">{BETTER[card.better]}</p>
    </li>
  );
}

export function KpiCards({ data }: { data: DashboardKpis }) {
  return (
    <ul aria-label="Key figures" className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
      {data.cards.map((card) => (
        <Card key={card.key} card={card} data={data} />
      ))}
    </ul>
  );
}
