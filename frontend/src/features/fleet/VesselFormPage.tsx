import { ArrowLeft, Loader2, Save } from "lucide-react";
import { useState } from "react";
import type { FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { Field, fieldAria } from "../../components/ui/Field.tsx";
import { PageHeader } from "../../components/ui/PageHeader.tsx";
import { ErrorState, LoadingState } from "../../components/ui/states.tsx";
import { BUTTON_PRIMARY, BUTTON_SECONDARY, FIELD, LINK } from "../../components/ui/styles.ts";
import { ApiError } from "../../lib/api.ts";
import { useSaveVessel, useVessel } from "./api.ts";
import { EMPTY_FORM, VESSEL_STATUSES, VESSEL_TYPES, toBody, toForm, validate } from "./model.ts";
import type { VesselDetail, VesselForm } from "./model.ts";

type Errors = Partial<Record<keyof VesselForm, string>>;

const CODE_HINT = "The code cannot change: other records point to it.";
const STATUS_HINT = "Inactive takes the vessel out of service; nothing is deleted.";

/** /fleet/new and /fleet/:code/edit. Needs vessels:write (Administrator, Operations Manager). */
export function VesselFormPage() {
  const { code } = useParams();
  if (!code) return <Form original={null} />;
  return <EditLoader code={code} />;
}

function EditLoader({ code }: { code: string }) {
  const vessel = useVessel(code);
  if (vessel.isPending) return <LoadingState label="Loading the vessel" />;
  if (vessel.isError)
    return <ErrorState error={vessel.error} onRetry={() => void vessel.refetch()} />;
  return <Form original={vessel.data} />;
}

function Form({ original }: { original: VesselDetail | null }) {
  const navigate = useNavigate();
  const save = useSaveVessel(original?.code ?? null);
  const start = original ? toForm(original) : EMPTY_FORM;
  const [form, setForm] = useState<VesselForm>(start);
  const [errors, setErrors] = useState<Errors>({});

  const serverFields = save.error instanceof ApiError ? save.error.fields : {};
  const errorFor = (name: keyof VesselForm) => errors[name] ?? serverFields[name];

  function set<K extends keyof VesselForm>(name: K, value: VesselForm[K]) {
    setForm((current) => ({ ...current, [name]: value }));
    setErrors((current) => ({ ...current, [name]: undefined }));
  }

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const found = validate(form, original === null);
    setErrors(found);
    if (Object.keys(found).length > 0) return;
    const body = toBody(form, original ? start : undefined);
    if (original && Object.keys(body).length === 0) {
      void navigate(`/fleet/${original.code}`);
      return;
    }
    save.mutate(body, { onSuccess: (saved) => void navigate(`/fleet/${saved.code}`) });
  }

  const text = (name: keyof VesselForm, label: string, hint?: string, props: object = {}) => (
    <Field id={name} label={label} error={errorFor(name)} hint={hint}>
      <input
        {...fieldAria(name, errorFor(name), hint)}
        value={form[name]}
        onChange={(event) => set(name, event.target.value)}
        className={FIELD}
        {...props}
      />
    </Field>
  );

  const backTo = original ? `/fleet/${original.code}` : "/fleet";
  const problem =
    save.error instanceof ApiError && Object.keys(save.error.fields).length === 0
      ? save.error
      : null;

  return (
    <div className="space-y-6">
      <Link to={backTo} className={`inline-flex items-center gap-1 text-sm ${LINK}`}>
        <ArrowLeft aria-hidden="true" className="size-4" />
        {original ? original.name : "Fleet"}
      </Link>
      <PageHeader
        title={original ? `Edit ${original.code}` : "New vessel"}
        description="Simulated vessels only: codes start with SIM-. Every change is recorded in the audit trail."
      />

      <form
        noValidate
        onSubmit={onSubmit}
        className="space-y-6 rounded-lg border border-ocean-800 bg-navy-900 px-4 py-5 sm:px-6"
      >
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          {original ? (
            <Field id="code" label="Code" hint={CODE_HINT}>
              <input
                {...fieldAria("code", undefined, CODE_HINT)}
                value={form.code}
                readOnly
                className={`${FIELD} opacity-70`}
              />
            </Field>
          ) : (
            text("code", "Code", "For example SIM-PSV-11", { autoCapitalize: "characters" })
          )}
          {text("name", "Name")}
          <Field id="vessel_type" label="Type">
            <select
              {...fieldAria("vessel_type")}
              value={form.vessel_type}
              onChange={(event) =>
                set("vessel_type", event.target.value as VesselForm["vessel_type"])
              }
              className={FIELD}
            >
              {Object.entries(VESSEL_TYPES).map(([value, name]) => (
                <option key={value} value={value}>
                  {value} · {name}
                </option>
              ))}
            </select>
          </Field>
          <Field id="status" label="Status" hint={STATUS_HINT}>
            <select
              {...fieldAria("status", undefined, STATUS_HINT)}
              value={form.status}
              onChange={(event) => set("status", event.target.value as VesselForm["status"])}
              className={FIELD}
            >
              {Object.entries(VESSEL_STATUSES).map(([value, { label }]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </Field>
          {text("deadweight_t", "Deadweight (t)", undefined, { inputMode: "decimal" })}
          {text("deck_area_m2", "Deck area (m²)", "Optional", { inputMode: "decimal" })}
          {text("fuel_capacity_m3", "Fuel capacity (m³)", undefined, { inputMode: "decimal" })}
          {text("crew_capacity", "Crew capacity", undefined, { inputMode: "numeric" })}
          {text("build_year", "Build year", undefined, { inputMode: "numeric" })}
          {text("home_port", "Home port")}
        </div>

        {problem && <ErrorState error={problem} />}

        <div className="flex flex-wrap gap-3">
          <button type="submit" disabled={save.isPending} className={BUTTON_PRIMARY}>
            {save.isPending ? (
              <Loader2 aria-hidden="true" className="size-4 animate-spin" />
            ) : (
              <Save aria-hidden="true" className="size-4" />
            )}
            {original ? "Save changes" : "Create vessel"}
          </button>
          <Link to={backTo} className={BUTTON_SECONDARY}>
            Cancel
          </Link>
        </div>
      </form>
    </div>
  );
}
