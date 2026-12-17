import { ArrowLeft, LayoutDashboard, Pencil } from "lucide-react";
import type { ReactNode } from "react";
import { Link, useParams } from "react-router";

import { PageHeader } from "../../components/ui/PageHeader.tsx";
import { StatusBadge } from "../../components/ui/StatusBadge.tsx";
import { ErrorState, LoadingState } from "../../components/ui/states.tsx";
import { BUTTON_SECONDARY, LINK } from "../../components/ui/styles.ts";
import { hasPermission, useSession } from "../auth/session.ts";
import { formatDecimal } from "../dashboard/format.ts";
import { useVessel } from "./api.ts";
import { VESSEL_STATUSES } from "./model.ts";

const DATE_TIME = new Intl.DateTimeFormat("en-US", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "UTC",
});

function utc(iso: string): string {
  return `${DATE_TIME.format(new Date(iso))} UTC`;
}

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="px-4 py-3">
      <dt className="text-xs text-ink-muted">{label}</dt>
      <dd className="mt-0.5 text-sm text-ink">{children}</dd>
    </div>
  );
}

export function VesselDetailPage() {
  const { code = "" } = useParams();
  const { data: user } = useSession();
  const vessel = useVessel(code);

  const back = (
    <Link to="/fleet" className={`inline-flex items-center gap-1 text-sm ${LINK}`}>
      <ArrowLeft aria-hidden="true" className="size-4" />
      Fleet
    </Link>
  );

  if (vessel.isPending) return <LoadingState label="Loading the vessel" />;
  if (vessel.isError) {
    return (
      <div className="space-y-4">
        {back}
        <ErrorState error={vessel.error} onRetry={() => void vessel.refetch()} />
      </div>
    );
  }

  const v = vessel.data;
  const mission = v.current_mission;
  return (
    <div className="space-y-6">
      {back}
      <PageHeader
        title={v.name}
        description={
          <span className="inline-flex flex-wrap items-center gap-x-3 gap-y-1">
            <span className="font-mono text-ink">{v.code}</span>
            <span>{v.vessel_type_name}</span>
            <StatusBadge {...VESSEL_STATUSES[v.status]} />
          </span>
        }
        actions={
          <>
            <Link to={`/?vessel=${v.code}`} className={BUTTON_SECONDARY}>
              <LayoutDashboard aria-hidden="true" className="size-4" />
              Dashboard
            </Link>
            {hasPermission(user, "vessels:write") && (
              <Link to={`/fleet/${v.code}/edit`} className={BUTTON_SECONDARY}>
                <Pencil aria-hidden="true" className="size-4" />
                Edit
              </Link>
            )}
          </>
        }
      />

      <section aria-labelledby="now-title" className="grid grid-cols-1 gap-3 md:grid-cols-3">
        <h2 id="now-title" className="sr-only">
          Right now
        </h2>
        <div className="rounded-lg border border-ocean-800 bg-navy-900 px-4 py-4">
          <p className="text-sm text-ink-muted">Current mission</p>
          {mission ? (
            <>
              <p className="mt-1 font-mono text-lg text-ink">{mission.code}</p>
              <p className="text-xs text-ink-muted">
                {mission.mission_type} · started {utc(mission.started_at)} · planned end{" "}
                {utc(mission.planned_end)}
              </p>
            </>
          ) : (
            <p className="mt-1 text-sm text-ink">Not on a mission</p>
          )}
        </div>
        <div className="rounded-lg border border-ocean-800 bg-navy-900 px-4 py-4">
          <p className="text-sm text-ink-muted">Equipment items</p>
          <p className="mt-1 font-mono text-2xl font-semibold text-ink">{v.equipment_count}</p>
          <Link to={`/equipment?vessel_code=${v.code}`} className={`text-xs ${LINK}`}>
            See the equipment
          </Link>
        </div>
        <div className="rounded-lg border border-ocean-800 bg-navy-900 px-4 py-4">
          <p className="text-sm text-ink-muted">Open maintenance orders</p>
          <p className="mt-1 font-mono text-2xl font-semibold text-ink">
            {v.open_maintenance_orders}
          </p>
          <Link to={`/maintenance?vessel_code=${v.code}`} className={`text-xs ${LINK}`}>
            See the orders
          </Link>
        </div>
      </section>

      <section
        aria-labelledby="facts-title"
        className="rounded-lg border border-ocean-800 bg-navy-900"
      >
        <h2
          id="facts-title"
          className="border-b border-ocean-800 px-4 py-3 text-sm font-semibold text-ink"
        >
          Particulars
        </h2>
        <dl className="grid grid-cols-1 divide-ocean-800/60 sm:grid-cols-2 lg:grid-cols-4">
          <Fact label="Deadweight">{formatDecimal(v.deadweight_t)} t</Fact>
          <Fact label="Deck area">
            {v.deck_area_m2 ? `${formatDecimal(v.deck_area_m2)} m²` : "—"}
          </Fact>
          <Fact label="Fuel capacity">{formatDecimal(v.fuel_capacity_m3)} m³</Fact>
          <Fact label="Crew capacity">{v.crew_capacity} people</Fact>
          <Fact label="Built">{v.build_year}</Fact>
          <Fact label="Home port">{v.home_port}</Fact>
          <Fact label="In service">{v.is_active ? "Yes" : "No (inactive)"}</Fact>
          <Fact label="Last change">{utc(v.updated_at)}</Fact>
        </dl>
      </section>
    </div>
  );
}
