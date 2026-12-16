"""Generates docs/data-dictionary.md from the ORM models.

The document is produced from the same metadata that Alembic uses, so it cannot describe
a different schema than the real one. tests/unit/test_data_dictionary.py fails when the
committed file is out of date.

Regenerate (from the backend folder):  uv run python -m app.db.data_dictionary
"""

import inspect
from pathlib import Path

from sqlalchemy import CheckConstraint, Column, Table, UniqueConstraint
from sqlalchemy.dialects import postgresql
from sqlalchemy.dialects.postgresql import ExcludeConstraint

from app.db.all_models import Base

OUTPUT = Path(__file__).resolve().parents[3] / "docs" / "data-dictionary.md"

# Tables without an ORM class (association tables) get their description here.
EXTRA_DESCRIPTIONS = {
    "role_permissions": "Links each role to its permissions (many-to-many).",
}

DIALECT = postgresql.dialect()


def _descriptions() -> dict[str, str]:
    result = dict(EXTRA_DESCRIPTIONS)
    for mapper in Base.registry.mappers:
        doc = inspect.getdoc(mapper.class_)
        if doc and mapper.class_.__doc__:  # only the class's own docstring, not inherited
            result[mapper.local_table.name] = " ".join(doc.split("\n\n")[0].split())
    return result


def _type(column: Column) -> str:
    return str(column.type.compile(dialect=DIALECT))


def _default(column: Column) -> str:
    if column.computed is not None:
        return f"computed: `{column.computed.sqltext}`"
    if column.identity is not None:
        return "identity (always)"
    if column.server_default is not None:
        arg = column.server_default.arg
        return f"`{getattr(arg, 'text', arg)}`"
    return ""


def _key(column: Column) -> str:
    parts = []
    if column.primary_key:
        parts.append("PK")
    for fk in column.foreign_keys:
        parts.append(f"FK → {fk.column.table.name}.{fk.column.name} ({fk.ondelete or 'NO ACTION'})")
    return ", ".join(parts)


def _constraints(table: Table) -> list[str]:
    lines = []
    for constraint in sorted(table.constraints, key=lambda c: str(c.name)):
        if isinstance(constraint, CheckConstraint):
            lines.append(f"- CHECK `{constraint.name}`: `{constraint.sqltext}`")
        elif isinstance(constraint, ExcludeConstraint):
            lines.append(
                f"- EXCLUDE `{constraint.name}`: no two rows with the same vessel and "
                "overlapping time range (cancelled rows ignored)"
            )
        elif isinstance(constraint, UniqueConstraint):
            columns = ", ".join(c.name for c in constraint.columns)
            lines.append(f"- UNIQUE ({columns})")
    for index in sorted(table.indexes, key=lambda i: str(i.name)):
        expressions = ", ".join(str(e) for e in index.expressions)
        kind = "UNIQUE INDEX" if index.unique else "INDEX"
        where = index.dialect_options["postgresql"].get("where")
        suffix = f" WHERE {where}" if where is not None else ""
        lines.append(f"- {kind} `{index.name}` ({expressions}){suffix}")
    return lines


def _er_diagram(tables: list[Table]) -> list[str]:
    lines = ["```mermaid", "erDiagram"]
    for table in tables:
        for fk in sorted(table.foreign_keys, key=lambda f: f.parent.name):
            parent = fk.column.table.name
            optional = "o" if fk.parent.nullable else "|"
            lines.append(f"    {parent} |{optional}--o{{ {table.name} : {fk.parent.name}")
    lines.append("```")
    return lines


def render() -> str:
    tables = sorted(Base.metadata.tables.values(), key=lambda t: t.name)
    descriptions = _descriptions()
    out = [
        "# Data dictionary",
        "",
        "> Generated from the ORM models by `uv run python -m app.db.data_dictionary`.",
        "> Do not edit by hand: change the models, add a migration, regenerate this file.",
        "",
        "All data is simulated. Codes of vessels and equipment start with `SIM-`.",
        "Timestamps are `TIMESTAMP WITH TIME ZONE` in UTC; money is `NUMERIC(14, 2)` in USD;",
        "the unit of every measure is part of the column name.",
        "",
        f"Tables: {len(tables)}.",
        "",
        "## Relationships",
        "",
        *_er_diagram(tables),
        "",
    ]
    for table in tables:
        out += [f"## {table.name}", ""]
        if table.name in descriptions:
            out += [descriptions[table.name], ""]
        out += ["| Column | Type | Null | Default | Key |", "| --- | --- | --- | --- | --- |"]
        for column in table.columns:
            null = "yes" if column.nullable else "no"
            cells = [column.name, _type(column), null, _default(column), _key(column)]
            out.append("| " + " | ".join(cells) + " |")
        constraints = _constraints(table)
        if constraints:
            out += ["", "**Constraints and indexes**", "", *constraints]
        out.append("")
    return "\n".join(out)


if __name__ == "__main__":
    OUTPUT.write_text(render(), encoding="utf-8", newline="\n")
    print(f"Wrote {OUTPUT}")
