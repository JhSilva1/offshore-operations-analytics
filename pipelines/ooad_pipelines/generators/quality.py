"""Plants known data-quality problems in the formatted rows, for the ETL (step 3.3) to catch.

Every planted problem is listed in injected_issues.csv with its file, row and column, so ETL
tests can check that each one is detected, fixed or rejected as intended. Each row gets at
most one problem. Rows are numbered from 1, without the header line.
"""

import numpy as np

ISSUE_KEY = "_issue"

# (table, issue, column, how many)
PLAN = (
    ("fuel_records", "duplicate_row", None, 40),
    ("fuel_records", "missing_value", "fuel_price_usd_per_m3", 25),
    ("fuel_records", "negative_value", "fuel_consumed_m3", 8),
    ("fuel_records", "out_of_range", "operating_hours", 6),
    ("fuel_records", "unit_liters_instead_of_m3", "fuel_consumed_m3", 10),
    ("fuel_records", "code_format", "vessel_code", 60),
    ("fuel_records", "date_format_dd_mm_yyyy", "record_date", 30),
    ("equipment_readings", "duplicate_row", None, 150),
    ("equipment_readings", "missing_value", "temperature_c", 80),
    ("equipment_readings", "orphan_reference", "equipment_code", 12),
    ("operational_costs", "negative_value", "amount", 5),
    ("operational_costs", "orphan_reference", "vessel_code", 4),
)


def _damage(issue: str, value: str, rng: np.random.Generator) -> str:
    match issue:
        case "missing_value":
            return ""
        case "negative_value":
            return value if value.startswith("-") else f"-{value}"
        case "out_of_range":
            return f"{float(rng.uniform(25, 30)):.1f}"
        case "unit_liters_instead_of_m3":
            return f"{float(value) * 1000:.1f}"
        case "code_format":
            return value.lower() if rng.random() < 0.5 else f" {value} "
        case "date_format_dd_mm_yyyy":
            year, month, day = value.split("-")
            return f"{day}/{month}/{year}"
        case "orphan_reference":
            # Same shape as a real code, but no such vessel exists (fleets stop at 10).
            return "SIM-PSV-99-ME1" if value.count("-") == 3 else "SIM-PSV-99"
    raise ValueError(issue)


def inject(tables: dict[str, list[dict[str, str]]], rng: np.random.Generator) -> list[dict]:
    """Change the formatted rows in place and return the list of planted issues."""
    for table in sorted({t for t, *_ in PLAN}):  # sorted: same order on every run
        rows = tables[table]
        used: set[int] = set()
        for plan_table, issue, column, count in PLAN:
            if plan_table != table:
                continue
            eligible = [
                i
                for i in range(len(rows))
                if i not in used and (column is None or rows[i][column] not in ("", None))
            ]
            if table == "operational_costs" and issue == "orphan_reference":
                # Only lines not tied to a fuel record or an order, so the link stays valid.
                eligible = [
                    i
                    for i in eligible
                    if not rows[i]["fuel_record_date"] and not rows[i]["maintenance_order_code"]
                ]
            chosen = sorted(rng.choice(eligible, size=count, replace=False).tolist())
            used.update(chosen)
            for i in chosen:
                row = rows[i]
                if issue == "duplicate_row":
                    row[ISSUE_KEY] = {"issue": "duplicated_source"}
                    continue
                original = row[column]
                row[column] = _damage(issue, original, rng)
                row[ISSUE_KEY] = {
                    "issue": issue,
                    "column": column,
                    "original_value": original,
                    "injected_value": row[column],
                }
        # Duplicates go right after their original row, as a repeated export line would.
        result: list[dict[str, str]] = []
        for row in rows:
            result.append(row)
            if row.get(ISSUE_KEY, {}).get("issue") == "duplicated_source":
                del row[ISSUE_KEY]
                copy = dict(row)
                copy[ISSUE_KEY] = {"issue": "duplicate_row", "duplicate_of": len(result)}
                result.append(copy)
        tables[table] = result

    issues: list[dict] = []
    for table in sorted(tables):
        for number, row in enumerate(tables[table], start=1):
            info = row.pop(ISSUE_KEY, None)
            if info is None:
                continue
            if info["issue"] == "duplicate_row":
                info = {
                    "issue": "duplicate_row",
                    "column": "",
                    "original_value": f"same as row {info['duplicate_of']}",
                    "injected_value": "",
                }
            issues.append({"table": table, "row": number, **info})
    return issues
