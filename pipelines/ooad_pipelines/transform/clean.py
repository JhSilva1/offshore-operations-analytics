"""Cleans each input file: fixes what can be fixed safely, rejects what cannot.

Four outcomes for a problem, each logged with file, row, column and values:

- removed:   an exact duplicate of an earlier row; the earlier row is kept.
- corrected: the right value is certain (code case and spaces, dd/mm/yyyy dates, fuel
             reported in litres instead of m3).
- imputed:   a missing value can be taken from the context (the fuel price is the same for
             every record of a month).
- rejected:  the right value is unknown (a negative quantity, a missing sensor value, a code
             that does not exist). The row is not loaded and goes to the rejected file.

The ETL never reads injected_issues.csv: that file is the answer key for the tests.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

import pandas as pd

from ooad_pipelines.extract.csv_files import SOURCE_ROW, TABLES
from ooad_pipelines.quality.specs import SPECS, TableSpec

# Above this rate, a consumption cannot be in m3. In the simulation the highest rate is
# below 2 m3/h and the lowest (a crew boat in port) is about 0.01 m3/h, which in litres reads
# as about 9 "m3"/h. A line at 5 separates the two with room on both sides.
LITRES_THRESHOLD_M3_PER_HOUR = 5.0

INTEGER = re.compile(r"^-?\d+$")
DECIMAL = re.compile(r"^-?\d+(\.\d+)?$")
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DMY_DATE = re.compile(r"^(\d{2})/(\d{2})/(\d{4})$")


@dataclass
class Issue:
    table: str
    source_row: int
    rule: str
    action: str  # removed | corrected | imputed | rejected
    column: str = ""
    value_before: str = ""
    value_after: str = ""


@dataclass
class TableResult:
    table: str
    rows_read: int
    clean: pd.DataFrame
    rejected: pd.DataFrame  # original values of rejected rows, plus rule and column
    issues: list[Issue] = field(default_factory=list)

    def count(self, action: str) -> int:
        return sum(issue.action == action for issue in self.issues)


class TableCleaner:
    def __init__(
        self,
        spec: TableSpec,
        frame: pd.DataFrame,
        accepted: dict[tuple[str, str], set[str]],
        fuel_keys: set[tuple[str, str, str]] | None = None,
    ) -> None:
        missing = [name for name in spec.column_names if name not in frame.columns]
        if missing:
            raise ValueError(f"{spec.name}.csv is missing columns: {', '.join(missing)}")
        self.spec = spec
        self.raw = frame
        self.df = frame[[SOURCE_ROW, *spec.column_names]].copy()
        self.accepted = accepted
        self.fuel_keys = fuel_keys or set()
        self.issues: list[Issue] = []
        self.rejected_parts: list[pd.DataFrame] = []

    # ------------------------------------------------------------------------ recording

    def _log(self, mask: pd.Series, rule: str, action: str, column: str, before: pd.Series) -> None:
        rows = self.df.loc[mask, SOURCE_ROW]
        after = self.df.loc[mask, column] if column else None
        for index, source_row in rows.items():
            self.issues.append(
                Issue(
                    table=self.spec.name,
                    source_row=int(source_row),
                    rule=rule,
                    action=action,
                    column=column,
                    value_before=str(before[index]) if column else "",
                    value_after=str(after[index]) if after is not None else "",
                )
            )

    def change(self, mask: pd.Series, column: str, values: pd.Series, rule: str, action: str):
        mask = mask & (values != self.df[column])
        if not mask.any():
            return
        before = self.df[column].copy()
        self.df.loc[mask, column] = values[mask]
        self._log(mask, rule, action, column, before)

    def reject(self, mask: pd.Series, rule: str, column: str = "") -> None:
        if not mask.any():
            return
        self._log(
            mask, rule, "rejected", column, self.df[column] if column else self.df[SOURCE_ROW]
        )
        original = self.raw.loc[self.raw[SOURCE_ROW].isin(self.df.loc[mask, SOURCE_ROW])].copy()
        original["_rule"] = rule
        original["_column"] = column
        self.rejected_parts.append(original)
        self.df = self.df.loc[~mask]

    def remove(self, mask: pd.Series, rule: str) -> None:
        if not mask.any():
            return
        self._log(mask, rule, "removed", "", self.df[SOURCE_ROW])
        self.df = self.df.loc[~mask]

    # ---------------------------------------------------------------------------- steps

    def normalize_text(self) -> None:
        for column in self.spec.columns:
            values = self.df[column.name]
            if column.kind == "code":
                self.change(
                    values != "",
                    column.name,
                    values.str.strip().str.upper(),
                    "code_format",
                    "corrected",
                )
            elif column.kind in ("enum", "bool"):
                stripped = values.str.strip()
                if column.kind == "bool":
                    stripped = stripped.str.lower()
                self.change(values != "", column.name, stripped, "whitespace", "corrected")

    def normalize_dates(self) -> None:
        for column in self.spec.columns:
            if column.kind != "date":
                continue
            values = self.df[column.name]
            parts = values.str.extract(DMY_DATE)
            dmy = parts[0].notna()
            iso = parts[2] + "-" + parts[1] + "-" + parts[0]
            self.change(dmy, column.name, iso.where(dmy, values), "date_format", "corrected")

    def remove_duplicates(self) -> None:
        self.remove(
            self.df.duplicated(subset=self.spec.column_names, keep="first"), "duplicate_row"
        )

    def check_required(self) -> None:
        for column in self.spec.columns:
            if column.required:
                self.reject(self.df[column.name] == "", "missing_value", column.name)

    def check_types(self) -> None:
        for column in self.spec.columns:
            values = self.df[column.name]
            present = values != ""
            match column.kind:
                case "int":
                    bad = present & ~values.str.match(INTEGER)
                case "decimal":
                    bad = present & ~values.str.match(DECIMAL)
                case "bool":
                    bad = present & ~values.isin(["true", "false"])
                case "date":
                    parsed = pd.to_datetime(
                        values.where(present), format="%Y-%m-%d", errors="coerce"
                    )
                    bad = present & (~values.str.match(ISO_DATE) | parsed.isna())
                case "datetime":
                    bad = present & ~values.map(_is_aware_datetime)
                case _:
                    continue
            self.reject(bad, "invalid_type", column.name)

    def _numbers(self, name: str) -> pd.Series:
        values = self.df[name]
        return pd.to_numeric(values.where(values != ""), errors="coerce")

    def check_ranges(self) -> None:
        for column in self.spec.columns:
            name = column.name
            if column.minimum is not None:
                if column.minimum >= 0:
                    self.reject((self._numbers(name) < 0).fillna(False), "negative_value", name)
                number = self._numbers(name)
                low = (
                    number <= column.minimum
                    if column.exclusive_minimum
                    else number < column.minimum
                )
                self.reject(low.fillna(False), "out_of_range", name)
            if column.maximum is not None:
                too_high = self._numbers(name) > column.maximum
                self.reject(too_high.fillna(False), "out_of_range", name)

    def check_allowed_values(self) -> None:
        for column in self.spec.columns:
            if column.allowed is not None:
                values = self.df[column.name]
                self.reject(
                    (values != "") & ~values.isin(column.allowed), "invalid_value", column.name
                )
            if column.max_length is not None:
                self.reject(
                    self.df[column.name].str.len() > column.max_length, "too_long", column.name
                )

    def check_references(self) -> None:
        for column in self.spec.columns:
            if column.references is None:
                continue
            known = self.accepted.get(column.references, set())
            values = self.df[column.name]
            self.reject((values != "") & ~values.isin(known), "orphan_reference", column.name)

    def check_unique_key(self) -> None:
        if self.spec.key:
            self.reject(
                self.df.duplicated(subset=list(self.spec.key), keep="first"),
                "duplicate_key",
                self.spec.key[0],
            )

    def run(self, extra_steps: dict[str, Callable[[TableCleaner], None]]) -> TableResult:
        rows_read = len(self.df)
        self.normalize_text()
        self.normalize_dates()
        self.remove_duplicates()
        if "impute" in extra_steps:
            extra_steps["impute"](self)
        self.check_required()
        self.check_types()
        if "correct" in extra_steps:
            extra_steps["correct"](self)
        self.check_ranges()
        self.check_allowed_values()
        self.check_references()
        if "check" in extra_steps:
            extra_steps["check"](self)
        self.check_unique_key()
        rejected = (
            pd.concat(self.rejected_parts, ignore_index=True)
            if self.rejected_parts
            else pd.DataFrame(columns=[*self.raw.columns, "_rule", "_column"])
        )
        return TableResult(
            table=self.spec.name,
            rows_read=rows_read,
            clean=self.df.reset_index(drop=True),
            rejected=rejected,
            issues=self.issues,
        )


def _is_aware_datetime(value: str) -> bool:
    """ISO 8601 with a time zone offset, as the database column is timestamptz."""
    try:
        return datetime.fromisoformat(value).tzinfo is not None
    except ValueError:
        return False


# ------------------------------------------------------------------ table-specific steps


def impute_fuel_price(cleaner: TableCleaner) -> None:
    """A missing price takes the price used by the other records of the same month."""
    df = cleaner.df
    month = df["record_date"].str[:7]
    known = df["fuel_price_usd_per_m3"] != ""
    by_month = (
        df[known]
        .groupby(month[known])["fuel_price_usd_per_m3"]
        .agg(lambda prices: prices.mode().iloc[0])
    )
    missing = ~known & month.isin(by_month.index)
    cleaner.change(
        missing, "fuel_price_usd_per_m3", month.map(by_month).fillna(""), "missing_value", "imputed"
    )


def correct_fuel_units(cleaner: TableCleaner) -> None:
    """Consumption reported in litres: divide by 1,000 (see LITRES_THRESHOLD_M3_PER_HOUR)."""
    df = cleaner.df
    consumed = pd.to_numeric(df["fuel_consumed_m3"], errors="coerce")
    hours = pd.to_numeric(df["operating_hours"], errors="coerce")
    litres = (hours > 0) & (consumed / hours > LITRES_THRESHOLD_M3_PER_HOUR)
    fixed = df["fuel_consumed_m3"].map(
        lambda value: (
            f"{(Decimal(value) / 1000).quantize(Decimal('0.001')):f}"
            if DECIMAL.match(value)
            else value
        )
    )
    cleaner.change(
        litres.fillna(False), "fuel_consumed_m3", fixed, "unit_litres_to_m3", "corrected"
    )


def check_cost_links(cleaner: TableCleaner) -> None:
    """A fuel cost line must point to a fuel record that is being loaded."""
    df = cleaner.df
    linked = (df["fuel_record_date"] != "") | (df["fuel_operating_mode"] != "")
    keys = pd.Series(
        list(
            zip(df["vessel_code"], df["fuel_record_date"], df["fuel_operating_mode"], strict=True)
        ),
        index=df.index,
        dtype=object,
    )
    cleaner.reject(linked & ~keys.isin(cleaner.fuel_keys), "orphan_reference", "fuel_record_date")


def check_budget_month(cleaner: TableCleaner) -> None:
    cleaner.reject(~cleaner.df["budget_month"].str.endswith("-01"), "out_of_range", "budget_month")


def check_hours_month(cleaner: TableCleaner) -> None:
    cleaner.reject(~cleaner.df["month"].str.endswith("-01"), "out_of_range", "month")


EXTRA_STEPS: dict[str, dict[str, Callable[[TableCleaner], None]]] = {
    "fuel_records": {"impute": impute_fuel_price, "correct": correct_fuel_units},
    "operational_costs": {"check": check_cost_links},
    "cost_budgets": {"check": check_budget_month},
    "hse_worked_hours": {"check": check_hours_month},
}
REFERENCED = {
    ("vessels", "code"),
    ("missions", "code"),
    ("equipment", "code"),
    ("maintenance_orders", "code"),
}


def clean_all(frames: dict[str, pd.DataFrame]) -> dict[str, TableResult]:
    """Clean every file in dependency order: a row can only point to rows that were kept."""
    accepted: dict[tuple[str, str], set[str]] = {}
    fuel_keys: set[tuple[str, str, str]] = set()
    results: dict[str, TableResult] = {}
    for table in TABLES:
        cleaner = TableCleaner(SPECS[table], frames[table], accepted, fuel_keys)
        result = cleaner.run(EXTRA_STEPS.get(table, {}))
        results[table] = result
        for ref_table, ref_column in REFERENCED:
            if ref_table == table:
                accepted[(ref_table, ref_column)] = set(result.clean[ref_column])
        if table == "fuel_records":
            fuel_keys = set(
                zip(
                    result.clean["vessel_code"],
                    result.clean["record_date"],
                    result.clean["operating_mode"],
                    strict=True,
                )
            )
    return results
