import { ArrowLeft, Loader2, Save } from "lucide-react";
import { useState } from "react";
import type { FormEvent } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router";

import { Field, fieldAria } from "../../components/ui/Field.tsx";
import { PageHeader } from "../../components/ui/PageHeader.tsx";
import { ErrorState, LoadingState } from "../../components/ui/states.tsx";
import { BUTTON_PRIMARY, BUTTON_SECONDARY, FIELD, LINK } from "../../components/ui/styles.ts";
import { ApiError } from "../../lib/api.ts";
import { useEquipmentOptions, useOrder, useSaveOrder } from "./api.ts";
import {
  MAINTENANCE_TYPES,
  PRIORITIES,
  emptyForm,
  toBody,
  toForm,
  todayUtc,
  validate,
} from "./model.ts";
import type { OrderDetail, OrderForm } from "./model.ts";

const FAILURE_HINT = "What failed, e.g. Fuel injector failure";

/** /maintenance/new (optionally ?equipment_code=...) and /maintenance/orders/:code/edit.
 * Needs maintenance:write (Administrator, Maintenance Analyst). */
export function OrderFormPage() {
  const { code } = useParams();
  if (!code) return <Form original={null} />;
  return <EditLoader code={code} />;
}

function EditLoader({ code }: { code: string }) {
  const order = useOrder(code);
  if (order.isPending) return <LoadingState label="Loading the order" />;
  if (order.isError) return <ErrorState error={order.error} onRetry={() => void order.refetch()} />;
  return <Form original={order.data} />;
}

function Form({ original }: { original: OrderDetail | null }) {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const equipment = useEquipmentOptions();
  const save = useSaveOrder(original?.code ?? null);
  const start = original ? toForm(original) : emptyForm(params.get("equipment_code") ?? "");
  const [form, setForm] = useState<OrderForm>(start);
  const [errors, setErrors] = useState<Partial<Record<keyof OrderForm, string>>>({});
  const today = todayUtc();

  const serverFields = save.error instanceof ApiError ? save.error.fields : {};
  const errorFor = (name: keyof OrderForm) => errors[name] ?? serverFields[name];
  const set = <K extends keyof OrderForm>(name: K, value: OrderForm[K]) => {
    setForm((current) => ({ ...current, [name]: value }));
    setErrors((current) => ({ ...current, [name]: undefined }));
  };

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const found = validate(form, original === null, today);
    setErrors(found);
    if (Object.keys(found).length > 0) return;
    const body = toBody(form, original ? start : undefined);
    if (original && Object.keys(body).length === 0) {
      void navigate(`/maintenance/orders/${original.code}`);
      return;
    }
    save.mutate(body, { onSuccess: (saved) => void navigate(`/maintenance/orders/${saved.code}`) });
  }

  const backTo = original ? `/maintenance/orders/${original.code}` : "/maintenance";
  const problem =
    save.error instanceof ApiError && Object.keys(save.error.fields).length === 0
      ? save.error
      : null;
  const corrective = form.maintenance_type === "CORRECTIVE";

  return (
    <div className="space-y-6">
      <Link to={backTo} className={`inline-flex items-center gap-1 text-sm ${LINK}`}>
        <ArrowLeft aria-hidden="true" className="size-4" />
        {original ? original.code : "Maintenance"}
      </Link>
      <PageHeader
        title={original ? `Edit ${original.code}` : "New maintenance order"}
        description={
          original
            ? "The equipment and the type of an order cannot change. Use the workflow buttons on the order to change its status."
            : "The order gets the next code (SIM-MO-A…) and starts as open. Every change is recorded in the audit trail."
        }
      />
      <form
        noValidate
        onSubmit={onSubmit}
        className="space-y-6 rounded-lg border border-ocean-800 bg-navy-900 px-4 py-5 sm:px-6"
      >
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <Field id="equipment_code" label="Equipment" error={errorFor("equipment_code")}>
            <select
              {...fieldAria("equipment_code", errorFor("equipment_code"))}
              value={form.equipment_code}
              disabled={original !== null}
              onChange={(event) => set("equipment_code", event.target.value)}
              className={FIELD}
            >
              <option value="">{equipment.isPending ? "Loading…" : "Choose the equipment"}</option>
              {(equipment.data?.items ?? []).map((item) => (
                <option key={item.code} value={item.code}>
                  {item.code} · {item.name}
                </option>
              ))}
              {original && (
                <option value={original.equipment_code}>{original.equipment_code}</option>
              )}
            </select>
          </Field>
          <Field id="maintenance_type" label="Type">
            <select
              {...fieldAria("maintenance_type")}
              value={form.maintenance_type}
              disabled={original !== null}
              onChange={(event) =>
                set("maintenance_type", event.target.value as OrderForm["maintenance_type"])
              }
              className={FIELD}
            >
              {Object.entries(MAINTENANCE_TYPES).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </Field>
          <Field id="title" label="Title" error={errorFor("title")}>
            <input
              {...fieldAria("title", errorFor("title"))}
              value={form.title}
              onChange={(event) => set("title", event.target.value)}
              className={FIELD}
            />
          </Field>
          <Field id="priority" label="Priority">
            <select
              {...fieldAria("priority")}
              value={form.priority}
              onChange={(event) => set("priority", event.target.value as OrderForm["priority"])}
              className={FIELD}
            >
              {Object.entries(PRIORITIES).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </Field>
          {corrective && (
            <Field
              id="failure_mode"
              label="Failure mode"
              error={errorFor("failure_mode")}
              hint={FAILURE_HINT}
            >
              <input
                {...fieldAria("failure_mode", errorFor("failure_mode"), FAILURE_HINT)}
                value={form.failure_mode}
                onChange={(event) => set("failure_mode", event.target.value)}
                className={FIELD}
              />
            </Field>
          )}
          <Field id="due_date" label="Due date" error={errorFor("due_date")} hint="Optional">
            <input
              {...fieldAria("due_date", errorFor("due_date"), "Optional")}
              type="date"
              min={original ? undefined : today}
              value={form.due_date}
              onChange={(event) => set("due_date", event.target.value)}
              className={FIELD}
            />
          </Field>
        </div>
        <Field id="description" label="Description" error={errorFor("description")} hint="Optional">
          <textarea
            {...fieldAria("description", errorFor("description"), "Optional")}
            rows={4}
            value={form.description}
            onChange={(event) => set("description", event.target.value)}
            className={FIELD}
          />
        </Field>

        {problem && <ErrorState error={problem} />}

        <div className="flex flex-wrap gap-3">
          <button type="submit" disabled={save.isPending} className={BUTTON_PRIMARY}>
            {save.isPending ? (
              <Loader2 aria-hidden="true" className="size-4 animate-spin" />
            ) : (
              <Save aria-hidden="true" className="size-4" />
            )}
            {original ? "Save changes" : "Open order"}
          </button>
          <Link to={backTo} className={BUTTON_SECONDARY}>
            Cancel
          </Link>
        </div>
      </form>
    </div>
  );
}
