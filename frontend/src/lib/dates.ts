// Dates from the API are UTC (timestamps end in Z); the pages show them in UTC and say so, so
// every viewer sees the same time as the database.

const DATE_TIME = new Intl.DateTimeFormat("en-US", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "UTC",
});
const DATE = new Intl.DateTimeFormat("en-US", { dateStyle: "medium", timeZone: "UTC" });

/** "2026-12-14T08:00:00Z" -> "Dec 14, 2026, 8:00 AM UTC" */
export function formatDateTimeUtc(iso: string | null | undefined): string {
  return iso ? `${DATE_TIME.format(new Date(iso))} UTC` : "—";
}

/** "2026-12-14" or a timestamp -> "Dec 14, 2026" */
export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  return DATE.format(new Date(iso.length === 10 ? `${iso}T00:00:00Z` : iso));
}
