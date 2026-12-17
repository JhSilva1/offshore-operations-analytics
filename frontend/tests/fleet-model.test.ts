import { describe, expect, it } from "vitest";

import { EMPTY_FORM, toBody, validate } from "../src/features/fleet/model.ts";
import type { VesselForm } from "../src/features/fleet/model.ts";

const VALID: VesselForm = {
  ...EMPTY_FORM,
  code: "SIM-PSV-11",
  name: "Tidal Tern",
  deadweight_t: "4100.50",
  fuel_capacity_m3: "900",
  crew_capacity: "20",
  build_year: "2018",
  home_port: "Base Beta",
};

describe("vessel form rules", () => {
  it("accepts a valid vessel", () => {
    expect(validate(VALID, true)).toEqual({});
  });

  it("refuses what the API would refuse", () => {
    const errors = validate(
      {
        ...VALID,
        code: "PSV-11",
        deadweight_t: "0",
        deck_area_m2: "1.234",
        crew_capacity: "501",
        build_year: "1979",
      },
      true,
    );
    expect(Object.keys(errors).sort()).toEqual(
      ["build_year", "code", "crew_capacity", "deadweight_t", "deck_area_m2"].sort(),
    );
  });

  it("does not check the code when editing (it cannot change)", () => {
    expect(validate({ ...VALID, code: "anything" }, false)).toEqual({});
  });

  it("sends nothing when nothing changed, and null for a cleared deck area", () => {
    const original = { ...VALID, deck_area_m2: "800.00" };
    expect(toBody(original, original)).toEqual({});
    expect(toBody({ ...original, deck_area_m2: "" }, original)).toEqual({ deck_area_m2: null });
  });
});
