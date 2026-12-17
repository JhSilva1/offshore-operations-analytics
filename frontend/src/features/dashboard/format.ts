// Display helpers for the dashboard. Values arrive as decimal strings equal to the reference
// SQL; these functions only format them, they never recompute a KPI.

/** "168742730.14" -> "168,742,730.14": thousands separators, the API's decimals kept as sent. */
export function formatDecimal(value: string | null | undefined): string {
  if (value === null || value === undefined) return "—";
  const negative = value.startsWith("-");
  const [whole = "0", fraction] = (negative ? value.slice(1) : value).split(".");
  const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return `${negative ? "-" : ""}${grouped}${fraction ? `.${fraction}` : ""}`;
}

const COMPACT = new Intl.NumberFormat("en-US", {
  notation: "compact",
  maximumFractionDigits: 1,
});

/** 168742730.14 -> "168.7M", for axes and headlines where the exact value is shown nearby. */
export function formatCompact(value: string | number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  return COMPACT.format(Number(value));
}

export function formatUsdCompact(value: string | number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  const text = formatCompact(Math.abs(Number(value)));
  return `${Number(value) < 0 ? "-" : ""}$${text}`;
}

/** "-0.34" stays "-0.34%"; a positive variance gets "+" so over-budget is not misread. */
export function formatSignedPercent(value: string | null | undefined): string {
  if (value === null || value === undefined) return "—";
  return `${value.startsWith("-") || value === "0" ? "" : "+"}${formatDecimal(value)}%`;
}

const MONTH = new Intl.DateTimeFormat("en-US", {
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});
const DAY = new Intl.DateTimeFormat("en-US", {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});

/** "2026-03-01" -> "Mar 2026" */
export function formatMonth(isoDate: string): string {
  return MONTH.format(new Date(`${isoDate}T00:00:00Z`));
}

/** "2026-03-01" -> "Mar 1, 2026" */
export function formatDay(isoDate: string): string {
  return DAY.format(new Date(`${isoDate}T00:00:00Z`));
}

/** The last day of a period whose end is exclusive: "2026-12-01" -> "2026-11-30". */
export function lastDay(exclusiveEnd: string): string {
  const day = new Date(`${exclusiveEnd}T00:00:00Z`);
  day.setUTCDate(day.getUTCDate() - 1);
  return day.toISOString().slice(0, 10);
}
