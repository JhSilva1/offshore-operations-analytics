"""Query parameters shared by the report endpoints: the period (start, end) and the vessel.

The rules for a period (defaults, limits) live in app/domain/kpi.py; this module only turns
them into FastAPI parameters and a 422 answer.
"""

from datetime import UTC, date, datetime
from typing import Annotated

from fastapi import Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from app.domain.kpi import PeriodError, resolve_period

NOTICE = "Simulated data for a portfolio project; not real company data."


class Period(BaseModel):
    start: date
    end: date = Field(description="Exclusive: the period ends the day before")


def _period(
    start: Annotated[
        date | None,
        Query(
            description="First day (inclusive). Default: 12 months before `end`",
            examples=["2025-12-01"],
        ),
    ] = None,
    end: Annotated[
        date | None,
        Query(
            description="Day after the last day (exclusive). Default: 1st of the current month",
            examples=["2026-12-01"],
        ),
    ] = None,
) -> Period:
    try:
        first, after_last = resolve_period(start, end, datetime.now(UTC).date())
    except PeriodError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from None
    return Period(start=first, end=after_last)


ReportPeriod = Annotated[Period, Depends(_period)]
VesselCode = Annotated[
    str | None,
    Query(
        description="Only this vessel; omit for the whole fleet",
        examples=["SIM-PSV-03"],
        max_length=20,
    ),
]
