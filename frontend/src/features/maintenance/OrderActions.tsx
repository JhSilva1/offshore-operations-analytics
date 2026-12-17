import { Loader2 } from "lucide-react";
import { useState } from "react";
import type { FormEvent } from "react";

import { Field, fieldAria } from "../../components/ui/Field.tsx";
import { ErrorState } from "../../components/ui/states.tsx";
import { BUTTON_PRIMARY, BUTTON_SECONDARY, FIELD } from "../../components/ui/styles.ts";
import { ApiError } from "../../lib/api.ts";
import { useSaveOrder } from "./api.ts";
import { ACTIONS, TRANSITIONS } from "./model.ts";
import type { OrderDetail, OrderStatus } from "./model.ts";

const MONEY = /^\d{1,12}(\.\d{1,2})?$/;
const HOURS = /^\d{1,6}(\.\d{1,2})?$/;

/**
 * The next steps of the workflow for an order that is not final. "Complete" asks for downtime
 * and costs first; "Cancel order" asks to confirm, because a cancelled order cannot be reopened.
 */
export function OrderActions({ order, showCosts }: { order: OrderDetail; showCosts: boolean }) {
  const save = useSaveOrder(order.code);
  const [step, setStep] = useState<"completed" | "cancelled" | null>(null);
  const [values, setValues] = useState({ downtime_hours: "", labor_cost: "", parts_cost: "" });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const next = TRANSITIONS[order.status];

  function move(status: OrderStatus) {
    if (status === "completed" || status === "cancelled") {
      setStep(status);
      return;
    }
    save.mutate({ status });
  }

  function complete(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const found: Record<string, string> = {};
    if (values.downtime_hours && !HOURS.test(values.downtime_hours)) {
      found.downtime_hours = "Hours, 0 or more, up to 2 decimals.";
    }
    for (const field of ["labor_cost", "parts_cost"] as const) {
      if (values[field] && !MONEY.test(values[field]))
        found[field] = "USD, 0 or more, up to 2 decimals.";
    }
    setErrors(found);
    if (Object.keys(found).length > 0) return;
    const body: Record<string, unknown> = { status: "completed" };
    for (const [key, value] of Object.entries(values)) if (value) body[key] = value;
    save.mutate(body, { onSuccess: () => setStep(null) });
  }

  const serverFields = save.error instanceof ApiError ? save.error.fields : {};
  const money = (
    name: "downtime_hours" | "labor_cost" | "parts_cost",
    label: string,
    hint?: string,
  ) => (
    <Field id={name} label={label} hint={hint} error={errors[name] ?? serverFields[name]}>
      <input
        {...fieldAria(name, errors[name] ?? serverFields[name], hint)}
        inputMode="decimal"
        value={values[name]}
        onChange={(event) => setValues((current) => ({ ...current, [name]: event.target.value }))}
        className={FIELD}
      />
    </Field>
  );

  return (
    <section
      aria-labelledby="workflow-title"
      className="space-y-3 rounded-lg border border-ocean-800 bg-navy-900 px-4 py-4"
    >
      <h2 id="workflow-title" className="text-sm font-semibold text-ink">
        Next step
      </h2>
      {step === null && (
        <div className="flex flex-wrap gap-2">
          {next.map((status) => (
            <button
              key={status}
              type="button"
              disabled={save.isPending}
              onClick={() => move(status)}
              className={
                status === "in_progress" || status === "completed"
                  ? BUTTON_PRIMARY
                  : BUTTON_SECONDARY
              }
            >
              {save.isPending && save.variables?.status === status && (
                <Loader2 aria-hidden="true" className="size-4 animate-spin" />
              )}
              {ACTIONS[status]}
            </button>
          ))}
        </div>
      )}

      {step === "completed" && (
        <form noValidate onSubmit={complete} aria-label="Complete the order" className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            {money("downtime_hours", "Downtime (hours)", "Empty: the hours since work started")}
            {showCosts && money("labor_cost", "Labor cost (USD)", "Optional")}
            {showCosts && money("parts_cost", "Parts cost (USD)", "Optional")}
          </div>
          <div className="flex flex-wrap gap-2">
            <button type="submit" disabled={save.isPending} className={BUTTON_PRIMARY}>
              {save.isPending && <Loader2 aria-hidden="true" className="size-4 animate-spin" />}
              Complete order
            </button>
            <button type="button" onClick={() => setStep(null)} className={BUTTON_SECONDARY}>
              Back
            </button>
          </div>
        </form>
      )}

      {step === "cancelled" && (
        <div
          role="alertdialog"
          aria-labelledby="cancel-title"
          aria-describedby="cancel-text"
          className="space-y-3"
        >
          <p id="cancel-title" className="text-sm font-semibold text-ink">
            Cancel order {order.code}?
          </p>
          <p id="cancel-text" className="text-sm text-ink-muted">
            A cancelled order cannot be reopened or changed. The cancellation is recorded in the
            audit trail.
          </p>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={save.isPending}
              onClick={() =>
                save.mutate({ status: "cancelled" }, { onSuccess: () => setStep(null) })
              }
              className="inline-flex items-center gap-2 rounded-md border border-critical/60 px-3 py-1.5 text-sm text-critical hover:bg-critical/10 disabled:opacity-60"
            >
              {save.isPending && <Loader2 aria-hidden="true" className="size-4 animate-spin" />}
              Yes, cancel the order
            </button>
            <button
              type="button"
              autoFocus
              onClick={() => setStep(null)}
              className={BUTTON_SECONDARY}
            >
              Keep it
            </button>
          </div>
        </div>
      )}

      {save.isError && Object.keys(serverFields).length === 0 && <ErrorState error={save.error} />}
    </section>
  );
}
