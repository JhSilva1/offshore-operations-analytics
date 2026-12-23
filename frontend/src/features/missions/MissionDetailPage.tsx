import { ArrowLeft, Lock } from "lucide-react";
import type { ReactNode } from "react";
import { Link, useParams } from "react-router";

import { PageHeader } from "../../components/ui/PageHeader.tsx";
import { StatusBadge } from "../../components/ui/StatusBadge.tsx";
import { ErrorState, LoadingState } from "../../components/ui/states.tsx";
import { LINK } from "../../components/ui/styles.ts";
import { formatDateTimeUtc } from "../../lib/dates.ts";
import { formatDecimal, formatSignedPercent } from "../dashboard/format.ts";
import { useMission } from "./api.ts";
import { MISSION_STATUSES, formatDelay } from "./model.ts";

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="px-4 py-3">
      <dt className="text-xs text-ink-muted">{label}</dt>
      <dd className="mt-0.5 text-sm text-ink">{children}</dd>
    </div>
  );
}

export function MissionDetailPage() {
  const { code = "" } = useParams();
  const mission = useMission(code);

  const back = (
    <Link to="/missions" className={`inline-flex items-center gap-1 text-sm ${LINK}`}>
      <ArrowLeft aria-hidden="true" className="size-4" />
      Missions
    </Link>
  );
  if (mission.isPending) return <LoadingState label="Loading the mission" />;
  if (mission.isError) {
    return (
      <div className="space-y-4">
        {back}
        <ErrorState error={mission.error} onRetry={() => void mission.refetch()} />
      </div>
    );
  }

  const m = mission.data;
  const usd = (value: string | null) => (value === null ? "—" : `${formatDecimal(value)} USD`);
  const open = m.status === "planned" || m.status === "in_progress";
  return (
    <div className="space-y-6">
      {back}
      <PageHeader
        title={`${m.origin} → ${m.destination}`}
        description={
          <span className="inline-flex flex-wrap items-center gap-x-3 gap-y-1">
            <span className="font-mono text-ink">{m.code}</span>
            <span>{m.mission_type_name}</span>
            <StatusBadge {...MISSION_STATUSES[m.status]} />
            {m.late && (
              <span className="rounded bg-warn/10 px-1.5 py-0.5 text-xs text-warn">
                {formatDelay(m.delay_hours)} past the planned end{open ? " so far" : ""}
              </span>
            )}
          </span>
        }
      />
      <p className="text-sm text-ink-muted">
        Read only: missions come from the simulation pipeline and cannot be edited here.
      </p>

      <section
        aria-labelledby="mission-facts"
        className="rounded-lg border border-ocean-800 bg-navy-900"
      >
        <h2
          id="mission-facts"
          className="border-b border-ocean-800 px-4 py-3 text-sm font-semibold text-ink"
        >
          Mission
        </h2>
        <dl className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4">
          <Fact label="Vessel">
            <Link to={`/fleet/${m.vessel_code}`} className={LINK}>
              {m.vessel_code}
            </Link>{" "}
            · {m.vessel_name}
          </Fact>
          <Fact label="Planned start">{formatDateTimeUtc(m.planned_start)}</Fact>
          <Fact label="Planned end">{formatDateTimeUtc(m.planned_end)}</Fact>
          <Fact label="Delay">{m.late ? formatDelay(m.delay_hours) : "On plan"}</Fact>
          <Fact label="Fuel">
            {formatDecimal(m.fuel_consumed_m3)} m³ · {m.fuel_records}{" "}
            {m.fuel_records === 1 ? "daily record" : "daily records"}
          </Fact>
          <Fact label="Actual start">{formatDateTimeUtc(m.actual_start)}</Fact>
          <Fact label="Actual end">{formatDateTimeUtc(m.actual_end)}</Fact>
          {m.costs_restricted ? (
            <Fact label="Costs">
              <span className="inline-flex items-center gap-1.5 text-ink-muted">
                <Lock aria-hidden="true" className="size-3.5 text-warn" /> Needs costs:read
              </span>
            </Fact>
          ) : (
            <Fact label="Direct cost">
              {m.actual_cost_usd === null ? (
                <>{usd(m.estimated_cost_usd)} estimated</>
              ) : (
                <>
                  {usd(m.actual_cost_usd)}{" "}
                  <span className="text-ink-muted">
                    of {usd(m.estimated_cost_usd)} estimated
                    {m.cost_variance_pct !== null &&
                      ` (${formatSignedPercent(m.cost_variance_pct)})`}
                  </span>
                </>
              )}
            </Fact>
          )}
        </dl>
      </section>
    </div>
  );
}
