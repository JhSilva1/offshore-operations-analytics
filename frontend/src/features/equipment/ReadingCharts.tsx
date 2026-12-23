import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceArea,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { formatDateTimeUtc } from "../../lib/dates.ts";
import { AXIS_TICK, GRID, SERIES_1, TooltipBox } from "../dashboard/charts.tsx";
import { formatDecimal } from "../dashboard/format.ts";
import { ANOMALY_KINDS, FLAG_TEXT, MEASURES, flagOf, rangeText } from "./model.ts";
import type { Anomaly, Reading, ReadingSeries } from "./model.ts";

const START_SIZE = { width: 320, height: 200 };
const DAY = new Intl.DateTimeFormat("en-US", {
  month: "short",
  day: "numeric",
  timeZone: "UTC",
});
const WARN = "var(--color-warn)";
const BAND = "var(--color-ocean-800)";
const FLAGGED = "var(--color-critical)";

type Point = {
  time: number;
  value: number;
  reading: Reading;
  outside: boolean;
  anomaly: Anomaly | undefined;
};

/**
 * One small chart per measure (temperature, pressure, vibration), each with its own scale, and
 * the type's simulated normal range as a shaded band. Readings outside the range get an amber dot;
 * readings the anomaly detection flagged on that sensor get a red ring. Both say so in the
 * tooltip, and the table below lists every value.
 */
export function ReadingCharts({
  series,
  anomalies = [],
}: {
  series: ReadingSeries;
  anomalies?: Anomaly[];
}) {
  return (
    <div className="grid grid-cols-1 gap-3 xl:grid-cols-3">
      {MEASURES.map((measure) => {
        const range = measure.range(series.normal_ranges);
        const flagged = new Map(
          anomalies
            .filter((anomaly) => anomaly.sensor === measure.key)
            .map((anomaly) => [new Date(anomaly.recorded_at).getTime(), anomaly]),
        );
        const points: Point[] = series.readings.map((reading) => {
          const time = new Date(reading.recorded_at).getTime();
          return {
            time,
            value: Number(measure.value(reading)),
            reading,
            outside: flagOf(measure.value(reading), range) !== "ok",
            anomaly: flagged.get(time),
          };
        });
        const outside = points.filter((point) => point.outside).length;
        const marked = points.filter((point) => point.anomaly).length;
        return (
          <section
            key={measure.key}
            aria-label={`${measure.label} readings`}
            className="rounded-lg border border-ocean-800 bg-navy-900 px-4 py-4"
          >
            <h3 className="text-sm font-semibold text-ink">
              {measure.label} <span className="font-normal text-ink-muted">({measure.unit})</span>
            </h3>
            <p className="mt-0.5 text-xs text-ink-muted">
              Normal range {rangeText(range, measure.unit)} (simulated) ·{" "}
              {outside === 0
                ? "every reading in range"
                : `${outside} of ${points.length} readings outside`}
              {marked > 0 && ` · ${marked} flagged by anomaly detection`}
            </p>
            <div className="mt-3 h-52">
              <ResponsiveContainer width="100%" height="100%" initialDimension={START_SIZE}>
                <LineChart data={points}>
                  <CartesianGrid vertical={false} stroke={GRID} strokeDasharray="3 3" />
                  <ReferenceArea
                    y1={range.min === null ? 0 : Number(range.min)}
                    y2={Number(range.max)}
                    fill={BAND}
                    fillOpacity={0.35}
                    ifOverflow="extendDomain"
                  />
                  <ReferenceLine y={Number(range.max)} stroke={BAND} strokeDasharray="4 4" />
                  <XAxis
                    dataKey="time"
                    type="number"
                    scale="time"
                    domain={["dataMin", "dataMax"]}
                    tickFormatter={(time: number) => DAY.format(new Date(time))}
                    tick={AXIS_TICK}
                    tickLine={false}
                    axisLine={{ stroke: GRID }}
                    minTickGap={24}
                  />
                  <YAxis tick={AXIS_TICK} tickLine={false} axisLine={false} width={44} />
                  <Tooltip
                    cursor={{ stroke: GRID }}
                    content={({ active, payload }) => {
                      const point = active
                        ? (payload as readonly { payload?: Point }[] | undefined)?.[0]?.payload
                        : undefined;
                      if (!point) return null;
                      const value = measure.value(point.reading);
                      return (
                        <TooltipBox
                          title={formatDateTimeUtc(point.reading.recorded_at)}
                          rows={[
                            {
                              label: measure.label,
                              value: `${formatDecimal(value)} ${measure.unit}`,
                            },
                            {
                              label: "Range check",
                              value: FLAG_TEXT[flagOf(value, range)],
                            },
                            ...(point.anomaly
                              ? [
                                  {
                                    label: "Flagged",
                                    value: `${ANOMALY_KINDS[point.anomaly.kind]}, usual ${formatDecimal(point.anomaly.baseline)} ${measure.unit}`,
                                  },
                                ]
                              : []),
                          ]}
                        />
                      );
                    }}
                  />
                  <Line
                    dataKey="value"
                    stroke={SERIES_1}
                    strokeWidth={2}
                    isAnimationActive={false}
                    dot={(props: { cx?: number; cy?: number; payload?: Point; index?: number }) =>
                      props.payload?.anomaly ? (
                        <circle
                          key={props.index}
                          cx={props.cx}
                          cy={props.cy}
                          r={5}
                          fill={props.payload.outside ? WARN : "none"}
                          stroke={FLAGGED}
                          strokeWidth={2}
                        />
                      ) : props.payload?.outside ? (
                        <circle
                          key={props.index}
                          cx={props.cx}
                          cy={props.cy}
                          r={4}
                          fill={WARN}
                          stroke="var(--color-navy-900)"
                          strokeWidth={2}
                        />
                      ) : (
                        <g key={props.index} />
                      )
                    }
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </section>
        );
      })}
    </div>
  );
}
