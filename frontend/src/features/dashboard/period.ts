// The dashboard period is chosen in whole months, so budget variance always compares whole
// months (backend: budget_months_complete). Months are "YYYY-MM"; API dates are "YYYY-MM-DD".

export type MonthRange = { from: string; to: string };

function addMonths(month: string, count: number): string {
  const [year = 0, number = 1] = month.split("-").map(Number);
  const index = year * 12 + (number - 1) + count;
  return `${Math.floor(index / 12)}-${String((index % 12) + 1).padStart(2, "0")}`;
}

/** The last 12 complete months, as the API's default period (UTC). */
export function defaultRange(today: Date): MonthRange {
  const current = `${today.getUTCFullYear()}-${String(today.getUTCMonth() + 1).padStart(2, "0")}`;
  return { from: addMonths(current, -12), to: addMonths(current, -1) };
}

/** Inclusive months -> the API's start (inclusive) and end (exclusive) dates. */
export function toApiPeriod(range: MonthRange): { start: string; end: string } {
  return { start: `${range.from}-01`, end: `${addMonths(range.to, 1)}-01` };
}

const MONTH_PATTERN = /^\d{4}-(0[1-9]|1[0-2])$/;

export function isMonth(value: string | null): value is string {
  return value !== null && MONTH_PATTERN.test(value);
}

/** null when the range is usable; otherwise the message to show next to the filters. */
export function rangeProblem(range: MonthRange): string | null {
  if (range.to < range.from) return "The last month must not be before the first month.";
  if (addMonths(range.from, 60) <= range.to) return "Choose at most 5 years.";
  return null;
}
