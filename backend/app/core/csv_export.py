"""CSV files for the list exports: one header row, UTF-8, cells safe from formula injection."""

import csv
import io
from collections.abc import Iterable, Mapping, Sequence

from fastapi import Response

from app.domain.listing import csv_safe

EXPORT_LIMIT = 10_000  # rows per file


def to_csv(columns: Sequence[str], rows: Iterable[Mapping[str, object]]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(columns)
    for row in rows:
        writer.writerow([csv_safe(row[column]) for column in columns])
    return buffer.getvalue()


def csv_response(content: str, filename: str) -> Response:
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
