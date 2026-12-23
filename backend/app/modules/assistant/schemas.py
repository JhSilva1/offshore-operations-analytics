"""Request and response of the assistant endpoint."""

from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.domain.fleet import CODE_PATTERN
from app.modules.assistant.guardrails import MAX_QUESTION_CHARS

NOTICE = "Simulated data for a portfolio project. Figures come from read-only tools."


class AskRequest(BaseModel):
    question: str = Field(
        min_length=1,
        max_length=MAX_QUESTION_CHARS,
        examples=["Which vessel burned the most fuel from Dec 2025 to Nov 2026?"],
    )


class CitationOut(BaseModel):
    tool: str
    source: str
    period_start: date | None = None
    period_end: date | None = Field(None, description="Exclusive")
    as_of: date | None = None
    subject: str | None = Field(None, description="Vessel or equipment code asked about")


class ToolUse(BaseModel):
    name: str
    arguments: dict[str, Any]
    ok: bool
    refused: str | None = Field(None, description="Why the backend did not run it")


class AssistantAnswer(BaseModel):
    notice: str = NOTICE
    answer: str
    citations: list[CitationOut] = []
    tools: list[ToolUse] = []
    refused: bool = Field(False, description="True when the question was refused before the model")
    refusal_code: str | None = None
    fallback: bool = Field(
        False,
        description="True when the model's text failed the number check and a template "
        "built from the tool results replaced it",
    )
    unsupported_numbers: list[str] = Field(
        [], description="Numbers in the model's text that no tool result supported"
    )
    model: str | None = None
    seconds: float


class AssistantStatus(BaseModel):
    enabled: bool
    model: str | None = None
    tools: list[str] = Field(description="The tools your role may use")


class SummaryRequest(BaseModel):
    start: date | None = Field(None, description="Inclusive; default: 12 months ago")
    end: date | None = Field(None, description="Exclusive")
    vessel_code: str | None = Field(None, pattern=CODE_PATTERN)


class ExecutiveSummary(BaseModel):
    notice: str = NOTICE
    summary: str
    source: Literal["model", "template"] = Field(
        description="model: the model's wording, every number checked; template: fixed sentences"
    )
    reason: str | None = Field(None, description="Why the template was used")
    unsupported_numbers: list[str] = []
    citation: CitationOut
    model: str | None = None
    seconds: float
