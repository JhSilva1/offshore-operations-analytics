import { AlertTriangle, ArrowLeft, CheckCircle2, CircleDashed } from "lucide-react";
import type { ReactNode } from "react";
import { Link, useParams, useSearchParams } from "react-router";

import { PageHeader } from "../../components/ui/PageHeader.tsx";
import { StatusBadge } from "../../components/ui/StatusBadge.tsx";
import { EmptyState, ErrorState, LoadingState } from "../../components/ui/states.tsx";
import { LINK } from "../../components/ui/styles.ts";
import { formatDate, formatDateTimeUtc } from "../../lib/dates.ts";
import { formatDecimal } from "../dashboard/format.ts";
import { useAnomalies, useEquipment, useReadings } from "./api.ts";
import {
  CRITICALITIES,
  EQUIPMENT_STATUSES,
  FLAG_TEXT,
  MEASURES,
  WINDOWS,
  rangeText,
  windowBounds,
} from "./model.ts";
import type { EquipmentDetail } from "./model.ts";
import { ReadingCharts } from "./ReadingCharts.tsx";
import { ReadingTable } from "./ReadingTable.tsx";

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="px-4 py-3">
      <dt className="text-xs text-ink-muted">{label}</dt>
      <dd className="mt-0.5 text-sm text-ink">{children}</dd>
    </div>
  );
}

/** Health in words with an icon: the latest reading against the simulated ranges. */
function Health({ item }: { item: EquipmentDetail }) {
  const latest = item.latest_reading;
  if (!latest) {
    return (
      <p className="flex items-center gap-2 text-sm text-ink-muted">
        <CircleDashed aria-hidden="true" className="size-4" /> No readings yet
      </p>
    );
  }
  const off = MEASURES.filter((measure) => latest.flags[measure.key] !== "ok");
  return off.length === 0 ? (
    <p className="flex items-center gap-2 text-sm text-ink">
      <CheckCircle2 aria-hidden="true" className="size-4 text-ok" /> Normal: the latest reading is
      inside every simulated range
    </p>
  ) : (
    <p className="flex items-center gap-2 text-sm text-ink">
      <AlertTriangle aria-hidden="true" className="size-4 text-warn" /> Warning:{" "}
      {off
        .map(
          (measure) =>
            `${measure.label.toLowerCase()} ${FLAG_TEXT[latest.flags[measure.key]].toLowerCase()}`,
        )
        .join(", ")}
    </p>
  );
}

export function EquipmentDetailPage() {
  const { code = "" } = useParams();
  const [params, setParams] = useSearchParams();
  const item = useEquipment(code);
  const days = WINDOWS.some((w) => String(w.days) === params.get("days"))
    ? Number(params.get("days"))
    : 30;
  const latest = item.data?.latest_reading?.recorded_at ?? null;
  const bounds = latest ? windowBounds(latest, days) : null;
  const readings = useReadings(code, bounds);
  const anomalies = useAnomalies(code, bounds);

  const back = (
    <Link to="/equipment" className={`inline-flex items-center gap-1 text-sm ${LINK}`}>
      <ArrowLeft aria-hidden="true" className="size-4" />
      Equipment
    </Link>
  );
  if (item.isPending) return <LoadingState label="Loading the equipment" />;
  if (item.isError) {
    return (
      <div className="space-y-4">
        {back}
        <ErrorState error={item.error} onRetry={() => void item.refetch()} />
      </div>
    );
  }

  const e = item.data;
  const reading = e.latest_reading;
  return (
    <div className="space-y-6">
      {back}
      <PageHeader
        title={e.name}
        description={
          <span className="inline-flex flex-wrap items-center gap-x-3 gap-y-1">
            <span className="font-mono text-ink">{e.code}</span>
            <span>{e.equipment_type_name}</span>
            <Link to={`/fleet/${e.vessel_code}`} className={LINK}>
              {e.vessel_code} · {e.vessel_name}
            </Link>
            <StatusBadge {...EQUIPMENT_STATUSES[e.status]} />
          </span>
        }
      />

      <section
        aria-labelledby="health-title"
        className="rounded-lg border border-ocean-800 bg-navy-900 px-4 py-4"
      >
        <h2 id="health-title" className="text-sm font-semibold text-ink">
          Health
        </h2>
        <div className="mt-2">
          <Health item={e} />
        </div>
        {reading && (
          <dl className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-3">
            {MEASURES.map((measure) => (
              <div key={measure.key} className="rounded-md border border-ocean-800 px-3 py-2">
                <dt className="text-xs text-ink-muted">{measure.label}</dt>
                <dd className="font-mono text-lg text-ink">
                  {formatDecimal(measure.value(reading))} {measure.unit}
                </dd>
                <dd className="text-xs text-ink-muted">
                  {FLAG_TEXT[reading.flags[measure.key]]} · range{" "}
                  {rangeText(measure.range(e.normal_ranges), measure.unit)}
                </dd>
              </div>
            ))}
          </dl>
        )}
        {reading && (
          <p className="mt-3 text-sm text-ink">
            Anomaly detection:{" "}
            {e.anomalies_last_30_days === 0
              ? "no reading flagged in the last 30 days"
              : `${e.anomalies_last_30_days} ${
                  e.anomalies_last_30_days === 1 ? "reading" : "readings"
                } flagged in the last 30 days`}
          </p>
        )}
        <p className="mt-3 text-xs text-ink-muted">
          {e.latest_reading
            ? `Latest reading ${formatDateTimeUtc(e.latest_reading.recorded_at)}. `
            : ""}
          Ranges are simulated for this equipment type, not manufacturer data. A reading outside
          them, or flagged by the statistical anomaly detection (a spike, or a drift the way wear
          moves the sensors), is a warning to look at the equipment, not a diagnosis.
        </p>
      </section>

      <section
        aria-labelledby="facts-title"
        className="rounded-lg border border-ocean-800 bg-navy-900"
      >
        <h2
          id="facts-title"
          className="border-b border-ocean-800 px-4 py-3 text-sm font-semibold text-ink"
        >
          Particulars and maintenance
        </h2>
        <dl className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4">
          <Fact label="Manufacturer">{e.manufacturer}</Fact>
          <Fact label="Criticality">{CRITICALITIES[e.criticality]}</Fact>
          <Fact label="Installed">{formatDate(e.installed_on)}</Fact>
          <Fact label="Hours run">{formatDecimal(e.operating_hours)} h</Fact>
          <Fact label="Last maintenance">{formatDate(e.last_maintenance_at)}</Fact>
          <Fact label="Next maintenance due">{formatDate(e.next_maintenance_due_at)}</Fact>
          <Fact label="Maintenance interval">
            every {e.normal_ranges.maintenance_interval_hours.toLocaleString("en-US")} h (simulated)
          </Fact>
          <Fact label="Open maintenance orders">
            <Link to={`/maintenance?equipment_code=${e.code}`} className={LINK}>
              {e.open_maintenance_orders}
            </Link>
          </Fact>
        </dl>
      </section>

      <section aria-labelledby="readings-title" className="space-y-3">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <h2 id="readings-title" className="text-base font-semibold text-ink">
            Sensor readings
          </h2>
          {latest && (
            <div role="group" aria-label="Reading window" className="flex gap-1">
              {WINDOWS.map((w) => (
                <button
                  key={w.days}
                  type="button"
                  aria-pressed={w.days === days}
                  onClick={() =>
                    setParams(w.days === 30 ? {} : { days: String(w.days) }, {
                      replace: true,
                    })
                  }
                  className={`rounded-md border px-3 py-1 text-sm transition-colors ${
                    w.days === days
                      ? "border-accent bg-accent/10 text-ink"
                      : "border-ocean-800 text-ink-muted hover:text-ink"
                  }`}
                >
                  {w.label}
                </button>
              ))}
            </div>
          )}
        </div>
        {!latest && <EmptyState title="No readings for this equipment yet" />}
        {readings.isPending && latest && <LoadingState label="Loading readings" />}
        {readings.isError && (
          <ErrorState error={readings.error} onRetry={() => void readings.refetch()} />
        )}
        {readings.data && (
          <>
            <p className="text-xs text-ink-muted">
              {formatDateTimeUtc(readings.data.start)} to {formatDateTimeUtc(readings.data.end)}
              {readings.data.truncated && " · showing the first 5,000 readings of this window"}
            </p>
            {anomalies.isError && (
              <p className="text-xs text-warn">
                Anomaly flags could not be loaded; the readings below are complete.
              </p>
            )}
            <ReadingCharts series={readings.data} anomalies={anomalies.data?.anomalies} />
            <ReadingTable series={readings.data} anomalies={anomalies.data?.anomalies} />
          </>
        )}
      </section>
    </div>
  );
}
