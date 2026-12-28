# API conventions

Rules every endpoint follows, so the modules of the MVP behave the same way. Interactive docs:
<http://localhost:8000/docs>.

## Access

- Sign-in: `POST /api/v1/auth/login` (web app, cookie) or `/auth/token` (Bearer) - ADR-0009.
- Each endpoint needs one permission (`resource:action`); 401 means not signed in, 403 means the
  role lacks the permission - ADR-0010. A test fails if an endpoint has no check.
- Cost values need `costs:read`; without it they come back as `null` with `restricted: true`.
  The cost reports (`/api/v1/costs/...`) are about costs only, so they need `costs:read` itself:
  the Viewer role gets 403 there.

## Lists

| Parameter | Meaning |
| --- | --- |
| `page`, `page_size` | Page number from 1; up to 200 items per page (default 50) |
| `sort` | One allowed field; `-` in front for descending (`-build_year`). Ties are broken by code |
| `search` | Text anywhere in the code or name, any letter case; `%` and `_` are matched literally |
| Filters | Named after the field (`vessel_type`, `status`); invalid values are a 422 |

Answer: `{"items": [...], "total": 3, "page": 1, "page_size": 50, "pages": 1}`.

## Reports

Report endpoints (`/dashboard/...`, `/fuel/summary`, `/fuel/daily`, `/fuel/monthly`,
`/costs/summary`, `/costs/monthly`, `/maintenance/reliability`) share three parameters:

| Parameter | Meaning |
| --- | --- |
| `start` | First day, inclusive |
| `end` | Day after the last day, exclusive |
| `vessel_code` | One vessel; omitted means the whole fleet. An unknown code is a 404 |

Without `start` and `end`, the period is the last 12 complete months. A period ends after it
starts, begins on or after 2000-01-01 and lasts at most 5 years; daily series last at most 366
days. Monthly series cut the period at calendar months, so the first and last month can be
partial. Every figure comes from a reference query in `analytics/sql/kpi/`
(`docs/kpi-catalog.md`).

## Writes

- Records are addressed by their code (`/vessels/SIM-PSV-01`), not by database ids.
- Some codes are chosen by the user (vessels, starting with `SIM-`); others are assigned by the API from a database sequence (maintenance orders: `SIM-MO-A00001`), so they never clash with the codes the ETL loads.
- `POST` returns 201 with a `Location` header; `PATCH` changes only the fields sent.
- Unknown fields are refused (422). Codes of simulated records start with `SIM-`.
- Nothing is deleted (decision D11): records leave by changing status (for example `inactive`).
- Every create, update and export is written to `audit_logs`; updates keep only the changed
  fields, before and after. The trail is append-only (a database trigger refuses `UPDATE`,
  `DELETE` and `TRUNCATE`) and is read with `GET /api/v1/audit` (permission `audit:read`,
  Administrator only): filters by user, action, entity and days (UTC, end day included),
  `GET /api/v1/audit/facets` for the filter values, and `GET /api/v1/audit/export.csv` with
  `reports:export` (the download is audited too). The portal shows it on the "Audit log" page.

## Errors

| Code | When |
| --- | --- |
| 401 | Not signed in, or the session expired |
| 403 | The role lacks the permission |
| 404 | No record with that code |
| 409 | A unique value (code, name) is already used |
| 422 | Invalid input: `{"detail": "message"}` for business rules, FastAPI's list format for field checks |
| 429 | Too many sign-in attempts |

## Numbers and dates

- Decimals are JSON strings (`"4200.00"`), so no digit is lost; money is never a float.
- Timestamps are ISO 8601 in UTC (`2026-11-29T10:00:00Z`): every database session runs with `timezone=UTC`. Dates are `YYYY-MM-DD`; period ends are exclusive.
- Timestamps sent to the API need a time zone (`Z` or `-03:00`); without one they are refused.

## CSV export

- `GET .../export.csv` with the same filters as the list; needs `reports:export` too.
- At most 10,000 rows; UTF-8; one header row.
- Cells that start with `=`, `+`, `-`, `@`, tab or carriage return get a leading `'`, so a
  spreadsheet does not run them as formulas (CSV injection). Numbers are written unchanged.
