import { formatDateTimeUtc } from "../../lib/dates.ts";
import { formatDecimal } from "../dashboard/format.ts";
import { ANOMALY_KINDS, FLAG_TEXT, MEASURES, flagOf } from "./model.ts";
import type { Anomaly, ReadingSeries } from "./model.ts";

/**
 * Every reading of the window as a table, newest first, with the range check in words and the
 * anomaly detection's flag, if any.
 */
export function ReadingTable({
  series,
  anomalies = [],
}: {
  series: ReadingSeries;
  anomalies?: Anomaly[];
}) {
  const rows = [...series.readings].reverse();
  const flagged = new Map(
    anomalies.map((anomaly) => [new Date(anomaly.recorded_at).getTime(), anomaly]),
  );
  return (
    <details className="rounded-lg border border-ocean-800 bg-navy-900">
      <summary className="cursor-pointer px-4 py-3 text-sm text-ink-muted hover:text-ink">
        Readings as a table ({rows.length})
      </summary>
      <div className="max-h-96 overflow-auto border-t border-ocean-800">
        <table className="w-full whitespace-nowrap text-sm">
          <caption className="sr-only">Sensor readings, newest first</caption>
          <thead className="sticky top-0 bg-navy-900 text-xs text-ink-muted">
            <tr>
              <th scope="col" className="px-3 py-2 text-left font-medium">
                Recorded
              </th>
              {MEASURES.map((measure) => (
                <th key={measure.key} scope="col" className="px-3 py-2 text-right font-medium">
                  {measure.label} ({measure.unit})
                </th>
              ))}
              <th scope="col" className="px-3 py-2 text-right font-medium">
                Hours run
              </th>
              <th scope="col" className="px-3 py-2 text-left font-medium">
                Anomaly flag
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-ocean-800/60 text-ink">
            {rows.map((reading) => {
              const anomaly = flagged.get(new Date(reading.recorded_at).getTime());
              return (
                <tr key={reading.recorded_at}>
                  <th scope="row" className="px-3 py-2 text-left font-normal">
                    {formatDateTimeUtc(reading.recorded_at)}
                  </th>
                  {MEASURES.map((measure) => {
                    const value = measure.value(reading);
                    const flag = flagOf(value, measure.range(series.normal_ranges));
                    return (
                      <td key={measure.key} className="px-3 py-2 text-right font-mono">
                        {formatDecimal(value)}
                        {flag !== "ok" && (
                          <span className="ml-2 font-sans text-xs text-warn">
                            {FLAG_TEXT[flag]}
                          </span>
                        )}
                      </td>
                    );
                  })}
                  <td className="px-3 py-2 text-right font-mono">
                    {formatDecimal(reading.operating_hours)}
                  </td>
                  <td className="px-3 py-2 text-left text-xs">
                    {anomaly ? (
                      <span className="font-semibold text-critical">
                        {ANOMALY_KINDS[anomaly.kind]} · {anomaly.sensor}
                      </span>
                    ) : (
                      <span className="text-ink-muted">—</span>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </details>
  );
}
