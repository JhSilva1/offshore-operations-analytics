"""ETL cleaning, checked against the generator's answer key (injected_issues.csv).

The ETL itself never reads the answer key; only these tests do.
"""

from decimal import Decimal
from pathlib import Path

import pandas as pd
import pytest

from ooad_pipelines.extract.csv_files import SOURCE_ROW, read_all
from ooad_pipelines.quality.report import reconcile
from ooad_pipelines.quality.specs import SPECS
from ooad_pipelines.transform.clean import (
    TableCleaner,
    clean_all,
    correct_fuel_units,
    impute_fuel_price,
)
from tests.conftest import read_csv

# What the ETL must do with each kind of planted problem: (action, rule)
EXPECTED = {
    ("fuel_records", "duplicate_row"): ("removed", "duplicate_row"),
    ("fuel_records", "code_format"): ("corrected", "code_format"),
    ("fuel_records", "date_format_dd_mm_yyyy"): ("corrected", "date_format"),
    ("fuel_records", "unit_liters_instead_of_m3"): ("corrected", "unit_litres_to_m3"),
    ("fuel_records", "missing_value"): ("imputed", "missing_value"),
    ("fuel_records", "negative_value"): ("rejected", "negative_value"),
    ("fuel_records", "out_of_range"): ("rejected", "out_of_range"),
    ("equipment_readings", "duplicate_row"): ("removed", "duplicate_row"),
    ("equipment_readings", "missing_value"): ("rejected", "missing_value"),
    ("equipment_readings", "orphan_reference"): ("rejected", "orphan_reference"),
    ("operational_costs", "negative_value"): ("rejected", "negative_value"),
    ("operational_costs", "orphan_reference"): ("rejected", "orphan_reference"),
}


@pytest.fixture(scope="module")
def results(generated_dir: Path):
    return clean_all(read_all(generated_dir))


def test_every_planted_problem_gets_the_expected_outcome(results, generated_dir: Path) -> None:
    found = {
        (issue.table, issue.source_row): issue
        for result in results.values()
        for issue in result.issues
    }
    planted = read_csv(generated_dir / "injected_issues.csv")
    assert planted
    for item in planted:
        issue = found.get((item["table"], int(item["row"])))
        assert issue is not None, item
        assert (issue.action, issue.rule) == EXPECTED[(item["table"], item["issue"])], item
        if issue.action in ("corrected", "imputed"):
            before, after = item["original_value"], issue.value_after
            if issue.rule == "unit_litres_to_m3":
                assert Decimal(after) == Decimal(before)
            else:
                assert after == before  # the fix restores exactly the original value


def test_nothing_else_is_flagged_except_follow_on_rejections(results, generated_dir: Path):
    planted = {(i["table"], int(i["row"])) for i in read_csv(generated_dir / "injected_issues.csv")}
    extra = [
        issue
        for result in results.values()
        for issue in result.issues
        if (issue.table, issue.source_row) not in planted
    ]
    # Only fuel cost lines whose fuel record was rejected (8 negative + 6 out of range).
    assert len(extra) == 14
    assert {(i.table, i.rule, i.column) for i in extra} == {
        ("operational_costs", "orphan_reference", "fuel_record_date")
    }


def test_clean_files_pass_without_any_issue(clean_dir: Path) -> None:
    results = clean_all(read_all(clean_dir))
    assert [issue for result in results.values() for issue in result.issues] == []
    assert reconcile(results) == {
        "fuel_records_without_cost_line": 0,
        "completed_orders_without_cost_line": 0,
    }
    for table, result in results.items():
        assert len(result.clean) == result.rows_read, table


def test_accepted_rows_have_the_canonical_format(results) -> None:
    fuel = results["fuel_records"].clean
    assert fuel["vessel_code"].str.fullmatch(r"SIM-[A-Z]+-\d{2}").all()
    assert fuel["record_date"].str.fullmatch(r"\d{4}-\d{2}-\d{2}").all()
    assert (fuel["fuel_price_usd_per_m3"] != "").all()
    rate = fuel["fuel_consumed_m3"].astype(float) / fuel["operating_hours"].astype(float)
    assert rate.max() < 5


def test_rejected_rows_keep_their_original_values(results, generated_dir: Path) -> None:
    rejected = results["fuel_records"].rejected
    source = read_csv(generated_dir / "fuel_records.csv")
    for _, row in rejected.iterrows():
        original = source[int(row[SOURCE_ROW]) - 1]
        assert row["fuel_consumed_m3"] == original["fuel_consumed_m3"]
        assert row["_rule"] in ("negative_value", "out_of_range")


# ------------------------------------------------------------------- single rules


def _fuel_frame(**overrides: list[str]) -> pd.DataFrame:
    rows = {
        "vessel_code": ["SIM-PSV-01", "SIM-PSV-01"],
        "record_date": ["2026-01-05", "2026-01-06"],
        "operating_mode": ["port", "port"],
        "operating_hours": ["24.0", "24.0"],
        "fuel_type": ["MGO", "MGO"],
        "fuel_consumed_m3": ["1.200", "1.100"],
        "fuel_price_usd_per_m3": ["700.00", "700.00"],
        "distance_nm": ["", ""],
        "mission_code": ["", ""],
    }
    rows.update(overrides)
    frame = pd.DataFrame(rows, dtype=str)
    frame.insert(0, SOURCE_ROW, range(1, len(frame) + 1))
    return frame


def _clean_fuel(frame: pd.DataFrame):
    accepted = {("vessels", "code"): {"SIM-PSV-01"}, ("missions", "code"): set()}
    cleaner = TableCleaner(SPECS["fuel_records"], frame, accepted)
    return cleaner.run({"impute": impute_fuel_price, "correct": correct_fuel_units})


def test_price_is_not_imputed_without_another_price_in_the_month() -> None:
    result = _clean_fuel(
        _fuel_frame(fuel_price_usd_per_m3=["", "700.00"], record_date=["2026-01-05", "2026-02-01"])
    )
    assert [(i.rule, i.action) for i in result.issues] == [("missing_value", "rejected")]


def test_same_key_with_different_values_keeps_the_first_row() -> None:
    result = _clean_fuel(_fuel_frame(record_date=["2026-01-05", "2026-01-05"]))
    assert [(i.source_row, i.rule, i.action) for i in result.issues] == [
        (2, "duplicate_key", "rejected")
    ]


def test_text_instead_of_a_number_is_rejected() -> None:
    result = _clean_fuel(_fuel_frame(fuel_consumed_m3=["1.2", "abc"]))
    assert [(i.rule, i.column) for i in result.issues] == [("invalid_type", "fuel_consumed_m3")]


def test_invalid_calendar_date_is_rejected() -> None:
    result = _clean_fuel(_fuel_frame(record_date=["2026-02-30", "31/01/2026"]))
    actions = sorted((i.rule, i.action) for i in result.issues)
    assert actions == [("date_format", "corrected"), ("invalid_type", "rejected")]


def test_missing_column_stops_the_run() -> None:
    frame = _fuel_frame().drop(columns=["fuel_price_usd_per_m3"])
    with pytest.raises(ValueError, match="fuel_price_usd_per_m3"):
        _clean_fuel(frame)
