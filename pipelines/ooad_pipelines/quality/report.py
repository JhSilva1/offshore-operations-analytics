"""Quality report of one ETL run: what was read, fixed, rejected and loaded.

Files written to the output folder (default data/processed/, ignored by git):
- quality_report.md and quality_report.json: totals per file and per rule;
- issues.csv: every problem found, one line per row and rule;
- rejected/<file>.csv: the rejected rows with their original values, rule and column.
"""

import csv
import json
from collections import Counter
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from ooad_pipelines.transform.clean import Issue, TableResult

DISCLAIMER = "SIMULATED DATA for a portfolio project. Not real data from any company."
ACTIONS = ("removed", "corrected", "imputed", "rejected")


def reconcile(results: dict[str, TableResult]) -> dict[str, int]:
    """Cross-file checks on the accepted rows. Reported, not fixed: a gap here usually means
    a related row was rejected, and someone has to decide what the right value is."""
    fuel = results["fuel_records"].clean
    costs = results["operational_costs"].clean
    orders = results["maintenance_orders"].clean
    fuel_keys = set(
        zip(fuel["vessel_code"], fuel["record_date"], fuel["operating_mode"], strict=True)
    )
    linked = costs[costs["fuel_record_date"] != ""]
    cost_keys = set(
        zip(
            linked["vessel_code"],
            linked["fuel_record_date"],
            linked["fuel_operating_mode"],
            strict=True,
        )
    )
    completed = set(orders.loc[orders["status"] == "completed", "code"])
    charged = set(costs.loc[costs["maintenance_order_code"] != "", "maintenance_order_code"])
    return {
        "fuel_records_without_cost_line": len(fuel_keys - cost_keys),
        "completed_orders_without_cost_line": len(completed - charged),
    }


def build_report(
    results: dict[str, TableResult],
    source: str,
    seed: int | None,
    load_counts: dict[str, dict[str, int]] | None,
    run_id: int | None,
) -> dict:
    tables = {}
    for table, result in results.items():
        tables[table] = {
            "rows_read": result.rows_read,
            **{action: result.count(action) for action in ACTIONS},
            "rejected_rows": len(result.rejected),
            "rows_accepted": len(result.clean),
            "load": (load_counts or {}).get(table),
        }
    rules = Counter(
        (issue.table, issue.rule, issue.action, issue.column)
        for result in results.values()
        for issue in result.issues
    )
    return {
        "disclaimer": DISCLAIMER,
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "etl_run_id": run_id,
        "mode": "load" if load_counts is not None else "dry-run (nothing written to the database)",
        "source": source,
        "seed": seed,
        "totals": {
            "rows_read": sum(t["rows_read"] for t in tables.values()),
            "rows_accepted": sum(t["rows_accepted"] for t in tables.values()),
            "rows_rejected": sum(t["rejected_rows"] for t in tables.values()),
            "duplicates_removed": sum(t["removed"] for t in tables.values()),
            "values_corrected": sum(t["corrected"] for t in tables.values()),
            "values_imputed": sum(t["imputed"] for t in tables.values()),
        },
        "reconciliation": reconcile(results),
        "tables": tables,
        "issues_by_rule": [
            {"table": t, "rule": r, "action": a, "column": c, "rows": n}
            for (t, r, a, c), n in sorted(rules.items())
        ],
    }


def _markdown(report: dict) -> str:
    totals = report["totals"]
    lines = [
        "# ETL quality report",
        "",
        f"> {report['disclaimer']}",
        "",
        f"- Created: {report['created_at']}",
        f"- ETL run id: {report['etl_run_id'] if report['etl_run_id'] is not None else '-'}",
        f"- Mode: {report['mode']}",
        f"- Source: `{report['source']}` (seed {report['seed']})",
        f"- Rows read: {totals['rows_read']:,}; accepted: {totals['rows_accepted']:,}; "
        f"rejected: {totals['rows_rejected']:,}",
        f"- Duplicates removed: {totals['duplicates_removed']:,}; values corrected: "
        f"{totals['values_corrected']:,}; values imputed: {totals['values_imputed']:,}",
        "",
        "## Per file",
        "",
        "| File | Read | Removed | Corrected | Imputed | Rejected | Accepted | Inserted | Updated"
        " | Unchanged | Replaced |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for table, t in report["tables"].items():
        load = t["load"] or {}

        def cell(key: str, load: dict = load) -> str:
            return f"{load[key]:,}" if key in load else "-"

        lines.append(
            f"| {table} | {t['rows_read']:,} | {t['removed']:,} | {t['corrected']:,} | "
            f"{t['imputed']:,} | {t['rejected_rows']:,} | {t['rows_accepted']:,} | "
            f"{cell('inserted')} | {cell('updated')} | {cell('unchanged')} | {cell('replaced')} |"
        )
    lines += [
        "",
        "## Reconciliation",
        "",
        "Gaps between related files after cleaning. They are reported, not fixed.",
        "",
        "| Check | Rows |",
        "| --- | ---: |",
    ]
    for check, rows in report["reconciliation"].items():
        lines.append(f"| {check.replace('_', ' ')} | {rows:,} |")
    lines += [
        "",
        "## Problems found",
        "",
        "| File | Rule | Action | Column | Rows |",
        "| --- | --- | --- | --- | ---: |",
    ]
    for item in report["issues_by_rule"]:
        lines.append(
            f"| {item['table']} | {item['rule']} | {item['action']} | {item['column'] or '-'}"
            f" | {item['rows']:,} |"
        )
    if not report["issues_by_rule"]:
        lines.append("| - | none | - | - | 0 |")
    lines += [
        "",
        "Every problem is listed row by row in `issues.csv`; rejected rows, with their original "
        "values, are in `rejected/`.",
        "",
    ]
    return "\n".join(lines)


def write_report(report: dict, results: dict[str, TableResult], folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "quality_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    markdown = folder / "quality_report.md"
    markdown.write_text(_markdown(report), encoding="utf-8", newline="\n")

    fields = list(Issue.__dataclass_fields__)
    with (folder / "issues.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for result in results.values():
            writer.writerows(asdict(issue) for issue in result.issues)

    rejected = folder / "rejected"
    rejected.mkdir(exist_ok=True)
    for table, result in results.items():
        result.rejected.to_csv(rejected / f"{table}.csv", index=False, lineterminator="\n")
    return markdown
