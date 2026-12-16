"""Planted data problems: each one must be where injected_issues.csv says it is."""

import json
from collections import Counter
from pathlib import Path

from ooad_pipelines.generators.quality import PLAN
from tests.conftest import read_csv


def test_issue_counts_match_the_plan_and_the_manifest(generated_dir: Path) -> None:
    issues = read_csv(generated_dir / "injected_issues.csv")
    counts = Counter(f"{i['table']}.{i['issue']}" for i in issues)
    assert counts == Counter({f"{table}.{issue}": count for table, issue, _, count in PLAN})
    manifest = json.loads((generated_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["injected_issues"] == dict(counts)


def test_each_issue_is_at_the_listed_row(generated_dir: Path) -> None:
    files = {}
    for issue in read_csv(generated_dir / "injected_issues.csv"):
        table = issue["table"]
        if table not in files:
            files[table] = read_csv(generated_dir / f"{table}.csv")
        rows = files[table]
        row = rows[int(issue["row"]) - 1]
        if issue["issue"] == "duplicate_row":
            assert row == rows[int(issue["row"]) - 2]
        else:
            assert row[issue["column"]] == issue["injected_value"]
            assert issue["injected_value"] != issue["original_value"]


def test_each_row_has_at_most_one_issue(generated_dir: Path) -> None:
    issues = read_csv(generated_dir / "injected_issues.csv")
    places = Counter((i["table"], i["row"]) for i in issues)
    assert max(places.values()) == 1


def test_orphan_codes_do_not_exist_in_the_master_data(generated_dir: Path) -> None:
    vessels = {r["code"] for r in read_csv(generated_dir / "vessels.csv")}
    equipment = {r["code"] for r in read_csv(generated_dir / "equipment.csv")}
    for issue in read_csv(generated_dir / "injected_issues.csv"):
        if issue["issue"] == "orphan_reference":
            assert issue["injected_value"] not in vessels | equipment
