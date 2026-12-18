# ADR-0012: AI layer - statistical anomaly detection and an assistant with read-only tools

- **Status:** Accepted
- **Date:** 2026-12-18

## Context

Phase 6 is optional. Its gate: an assistant answers 7 sample questions citing period and
source, and tests prove it refuses free SQL and writes. The project rules say that AI must not
run arbitrary SQL, change records or take operational decisions; that it reads only authorized
data through predefined tools; that an LLM never replaces a deterministic calculation; and that
free or local options come first, with paid services only after the owner approves them.

## Decision

Approved by the owner on 2026-12-18 (decisions D16 to D20):

- **D16 - Anomaly detection is statistics, not an LLM.** Per equipment and sensor: a robust
  rolling baseline (median and interquartile range of earlier readings) finds single spikes,
  and a smoothed health index of temperature, pressure and vibration finds slow drifts before
  failures. The flags go to the table `equipment_anomalies` (migration 0007), written by
  `python -m ooad_pipelines.anomalies`. The generator's answer key (`injected_anomaly`) is used
  only to measure the result; it is never an input and never leaves the database.
- **D17 - The LLM provider is configurable.** The backend talks to any OpenAI-compatible
  endpoint set in `.env` (`LLM_BASE_URL`, `LLM_MODEL`, optional `LLM_API_KEY`). The default is a
  local Ollama server, free and with no data leaving the machine. Hosted free tiers (Groq,
  Gemini) are documented as alternatives. With no configuration the assistant is off and the
  portal says so. Tests and CI use a fake LLM.
- **D18 - The assistant only calls fixed read-only tools.** A closed list (KPIs for a period,
  fuel by vessel, cost against budget, overdue orders, anomalies by equipment, vessel list),
  each reusing the reference queries, with arguments validated by Pydantic. The model never
  writes SQL. The tools run in a `READ ONLY` transaction with the asking user's permissions,
  so a Viewer still cannot see costs.
- **D19 - Numbers never come from the LLM.** Each answer carries citations (tool, period,
  source) built by the backend. Every number in the text is checked against the tool results;
  if one does not match, the answer falls back to a fixed template.
- **D20 - Audit and limits.** Each question is logged (user, question, tools called) and the
  endpoint is rate-limited.

## Consequences

- The anomaly flags can be measured: precision, recall, drift episodes found and days of
  warning are in `docs/anomaly-detection.md` and in the report each run writes.
- The assistant cannot do more than the tools allow. Adding a capability means adding and
  testing a tool, not changing a prompt.
- Answer quality depends on the local model the owner's machine can run; the guardrails and
  the numbers do not.
- `equipment_anomalies` must be refreshed after each ETL load: the command replaces all rows.
