# ADR-0005: Single currency and explicit units

- **Status:** Accepted
- **Date:** 2026-12-15

## Context

KPIs such as fuel consumption per operating hour, operating cost per vessel and estimated CO₂ emissions are only meaningful when units are unambiguous. Mixing currencies would require exchange-rate data that a simulated project does not have.

## Decision

| Quantity | Unit | Column name example |
| --- | --- | --- |
| Money | USD, stored as `NUMERIC(14,2)` | `amount`, with `currency CHAR(3) = 'USD'` |
| Fuel volume | cubic meters (m³) | `fuel_consumed_m3` |
| Time | hours | `operating_hours`, `downtime_hours` |
| Temperature | degrees Celsius | `temperature_c` |
| Pressure | bar | `pressure_bar` |
| Vibration | millimeters per second (RMS velocity) | `vibration_mm_s` |
| Mass (vessel capacity) | metric tonnes | `deadweight_t` |
| Timestamps | UTC, `TIMESTAMPTZ` | `recorded_at` |

The unit is always part of the column name. Money is never stored as a floating-point type.

## Consequences

- No currency conversion logic.
- The frontend formats values for display; the database never stores formatted strings.
- Every simulated range and conversion factor (for example, fuel density and CO₂ emission factor) is documented in the KPI catalog as a simulation assumption, not as an official industry parameter.

## Alternatives considered

- **BRL:** closer to the owner's context, but offshore contracts and fuel are commonly priced in USD.
- **Fuel in tonnes:** common in emission reporting, but adds a density conversion to every consumption chart. The conversion happens only in the CO₂ calculation.
