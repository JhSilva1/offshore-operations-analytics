// Fleet types, labels and form rules. The limits mirror the API (backend/app/modules/fleet/
// schemas.py), so most mistakes are caught before sending; the API checks them again.

import type { Tone } from "../../components/ui/StatusBadge.tsx";

export const VESSEL_TYPES = {
  PSV: "Platform Supply Vessel",
  AHTS: "Anchor Handling Tug Supply",
  RSV: "ROV Support Vessel",
  OSRV: "Oil Spill Response Vessel",
  CREW: "Crew Boat",
} as const;
export type VesselType = keyof typeof VESSEL_TYPES;

export const VESSEL_STATUSES: Record<VesselStatus, { label: string; tone: Tone }> = {
  operating: { label: "Operating", tone: "ok" },
  standby: { label: "Standby", tone: "neutral" },
  maintenance: { label: "In maintenance", tone: "warn" },
  dry_dock: { label: "Dry dock", tone: "warn" },
  inactive: { label: "Inactive", tone: "muted" },
};
export type VesselStatus = "operating" | "standby" | "maintenance" | "dry_dock" | "inactive";

export type Vessel = {
  code: string;
  name: string;
  vessel_type: VesselType;
  status: VesselStatus;
  is_active: boolean;
  deadweight_t: string;
  deck_area_m2: string | null;
  fuel_capacity_m3: string;
  crew_capacity: number;
  build_year: number;
  home_port: string;
  updated_at: string;
};

export type VesselDetail = Vessel & {
  vessel_type_name: string;
  equipment_count: number;
  open_maintenance_orders: number;
  current_mission: {
    code: string;
    mission_type: string;
    started_at: string;
    planned_end: string;
  } | null;
};

/** The form keeps every value as typed text; `toBody` turns it into what the API expects. */
export type VesselForm = {
  code: string;
  name: string;
  vessel_type: VesselType;
  status: VesselStatus;
  deadweight_t: string;
  deck_area_m2: string;
  fuel_capacity_m3: string;
  crew_capacity: string;
  build_year: string;
  home_port: string;
};

export const EMPTY_FORM: VesselForm = {
  code: "SIM-",
  name: "",
  vessel_type: "PSV",
  status: "standby",
  deadweight_t: "",
  deck_area_m2: "",
  fuel_capacity_m3: "",
  crew_capacity: "",
  build_year: "",
  home_port: "",
};

export function toForm(vessel: Vessel): VesselForm {
  return {
    code: vessel.code,
    name: vessel.name,
    vessel_type: vessel.vessel_type,
    status: vessel.status,
    deadweight_t: vessel.deadweight_t,
    deck_area_m2: vessel.deck_area_m2 ?? "",
    fuel_capacity_m3: vessel.fuel_capacity_m3,
    crew_capacity: String(vessel.crew_capacity),
    build_year: String(vessel.build_year),
    home_port: vessel.home_port,
  };
}

const CODE = /^SIM-[A-Z]{2,6}-\d{2,3}$/;
const DECIMAL = /^\d{1,8}(\.\d{1,2})?$/;
const WHOLE = /^\d+$/;

/** Field -> message for every value the API would refuse; empty when the form can be sent. */
export function validate(
  form: VesselForm,
  creating: boolean,
): Partial<Record<keyof VesselForm, string>> {
  const errors: Partial<Record<keyof VesselForm, string>> = {};
  if (creating && !CODE.test(form.code.trim())) {
    errors.code = "Use SIM-, 2 to 6 capital letters, a dash and 2 or 3 digits (SIM-PSV-11).";
  }
  if (form.name.trim().length < 2) errors.name = "At least 2 characters.";
  if (form.home_port.trim().length < 2) errors.home_port = "At least 2 characters.";
  for (const field of ["deadweight_t", "fuel_capacity_m3"] as const) {
    if (!DECIMAL.test(form[field].trim()) || Number(form[field]) <= 0) {
      errors[field] = "A number above 0, with up to 2 decimals.";
    }
  }
  if (
    form.deck_area_m2.trim() &&
    (!DECIMAL.test(form.deck_area_m2.trim()) || Number(form.deck_area_m2) <= 0)
  ) {
    errors.deck_area_m2 = "Leave empty, or a number above 0 with up to 2 decimals.";
  }
  const crew = Number(form.crew_capacity);
  if (!WHOLE.test(form.crew_capacity.trim()) || crew < 1 || crew > 500) {
    errors.crew_capacity = "A whole number from 1 to 500.";
  }
  const year = Number(form.build_year);
  if (!WHOLE.test(form.build_year.trim()) || year < 1980 || year > 2030) {
    errors.build_year = "A year from 1980 to 2030.";
  }
  return errors;
}

/** The JSON body for POST (all fields) or PATCH (only the fields that changed). */
export function toBody(form: VesselForm, original?: VesselForm): Record<string, unknown> {
  const body: Record<string, unknown> = {
    code: form.code.trim(),
    name: form.name.trim(),
    vessel_type: form.vessel_type,
    status: form.status,
    deadweight_t: form.deadweight_t.trim(),
    deck_area_m2: form.deck_area_m2.trim() || null,
    fuel_capacity_m3: form.fuel_capacity_m3.trim(),
    crew_capacity: Number(form.crew_capacity),
    build_year: Number(form.build_year),
    home_port: form.home_port.trim(),
  };
  if (!original) return body;
  const before = toBody(original);
  delete body.code; // a vessel's code never changes
  for (const key of Object.keys(body)) {
    if (body[key] === before[key]) delete body[key];
  }
  return body;
}
