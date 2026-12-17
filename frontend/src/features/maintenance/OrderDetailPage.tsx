import { ArrowLeft, Lock, Pencil } from "lucide-react";
import type { ReactNode } from "react";
import { Link, useParams } from "react-router";

import { PageHeader } from "../../components/ui/PageHeader.tsx";
import { StatusBadge } from "../../components/ui/StatusBadge.tsx";
import { ErrorState, LoadingState } from "../../components/ui/states.tsx";
import { BUTTON_SECONDARY, LINK } from "../../components/ui/styles.ts";
import { formatDate, formatDateTimeUtc } from "../../lib/dates.ts";
import { hasPermission, useSession } from "../auth/session.ts";
import { formatDecimal } from "../dashboard/format.ts";
import { CRITICALITIES } from "../equipment/model.ts";
import type { Criticality } from "../equipment/model.ts";
import { useOrder } from "./api.ts";
import { MAINTENANCE_TYPES, ORDER_STATUSES, PRIORITIES, TRANSITIONS } from "./model.ts";
import { OrderActions } from "./OrderActions.tsx";

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="px-4 py-3">
      <dt className="text-xs text-ink-muted">{label}</dt>
      <dd className="mt-0.5 text-sm text-ink">{children}</dd>
    </div>
  );
}

export function OrderDetailPage() {
  const { code = "" } = useParams();
  const { data: user } = useSession();
  const order = useOrder(code);

  const back = (
    <Link to="/maintenance" className={`inline-flex items-center gap-1 text-sm ${LINK}`}>
      <ArrowLeft aria-hidden="true" className="size-4" />
      Maintenance
    </Link>
  );
  if (order.isPending) return <LoadingState label="Loading the order" />;
  if (order.isError) {
    return (
      <div className="space-y-4">
        {back}
        <ErrorState error={order.error} onRetry={() => void order.refetch()} />
      </div>
    );
  }

  const o = order.data;
  const final = TRANSITIONS[o.status].length === 0;
  const canWrite = hasPermission(user, "maintenance:write");
  const usd = (value: string | null) => (value === null ? "—" : `${formatDecimal(value)} USD`);
  return (
    <div className="space-y-6">
      {back}
      <PageHeader
        title={o.title}
        description={
          <span className="inline-flex flex-wrap items-center gap-x-3 gap-y-1">
            <span className="font-mono text-ink">{o.code}</span>
            <span>{MAINTENANCE_TYPES[o.maintenance_type]}</span>
            <span>Priority {PRIORITIES[o.priority].toLowerCase()}</span>
            <StatusBadge {...ORDER_STATUSES[o.status]} />
            {o.overdue && (
              <span className="rounded bg-warn/10 px-1.5 py-0.5 text-xs text-warn">
                {o.days_overdue} {o.days_overdue === 1 ? "day" : "days"} past the due date
              </span>
            )}
          </span>
        }
        actions={
          canWrite &&
          !final && (
            <Link to={`/maintenance/orders/${o.code}/edit`} className={BUTTON_SECONDARY}>
              <Pencil aria-hidden="true" className="size-4" />
              Edit
            </Link>
          )
        }
      />

      {canWrite && !final && <OrderActions order={o} showCosts={!o.costs_restricted} />}
      {final && (
        <p className="text-sm text-ink-muted">
          This order is {ORDER_STATUSES[o.status].label.toLowerCase()} and can no longer change.
        </p>
      )}

      <section
        aria-labelledby="order-facts"
        className="rounded-lg border border-ocean-800 bg-navy-900"
      >
        <h2
          id="order-facts"
          className="border-b border-ocean-800 px-4 py-3 text-sm font-semibold text-ink"
        >
          Order
        </h2>
        <dl className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4">
          <Fact label="Equipment">
            <Link to={`/equipment/${o.equipment_code}`} className={LINK}>
              {o.equipment_code}
            </Link>{" "}
            · {o.equipment_name}
          </Fact>
          <Fact label="Vessel">
            <Link to={`/fleet/${o.vessel_code}`} className={LINK}>
              {o.vessel_code}
            </Link>{" "}
            · {o.vessel_name}
          </Fact>
          <Fact label="Equipment criticality">
            {CRITICALITIES[o.equipment_criticality as Criticality] ?? o.equipment_criticality}
          </Fact>
          <Fact label="Failure mode">{o.failure_mode ?? "—"}</Fact>
          <Fact label="Opened">{formatDateTimeUtc(o.opened_at)}</Fact>
          <Fact label="Due">{formatDate(o.due_date)}</Fact>
          <Fact label="Work started">{formatDateTimeUtc(o.started_at)}</Fact>
          <Fact label="Completed">{formatDateTimeUtc(o.completed_at)}</Fact>
          <Fact label="Downtime">
            {o.downtime_hours === null ? "—" : `${formatDecimal(o.downtime_hours)} h`}
          </Fact>
          {o.costs_restricted ? (
            <Fact label="Costs">
              <span className="inline-flex items-center gap-1.5 text-ink-muted">
                <Lock aria-hidden="true" className="size-3.5 text-warn" /> Needs costs:read
              </span>
            </Fact>
          ) : (
            <>
              <Fact label="Labor cost">{usd(o.labor_cost)}</Fact>
              <Fact label="Parts cost">{usd(o.parts_cost)}</Fact>
            </>
          )}
        </dl>
        <div className="border-t border-ocean-800 px-4 py-3">
          <h3 className="text-xs text-ink-muted">Description</h3>
          <p className="mt-1 whitespace-pre-line text-sm text-ink">
            {o.description || "No description."}
          </p>
        </div>
      </section>
    </div>
  );
}
