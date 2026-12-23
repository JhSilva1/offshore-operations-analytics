"""Assistant endpoints (phase 6, ADR-0012). Every signed-in user may ask; each tool still needs
the permission of its page, so a Viewer's assistant cannot see costs either."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.rate_limit import assistant_limit, limiter
from app.db.session import get_db
from app.integrations.llm import LlmClient, LlmError, LlmUnavailableError, llm_from_settings
from app.modules.assistant import service, summary
from app.modules.assistant.schemas import (
    AskRequest,
    AssistantAnswer,
    AssistantStatus,
    ExecutiveSummary,
    SummaryRequest,
)
from app.modules.assistant.tools import ToolRefusedError, available_tools
from app.modules.auth.dependencies import CurrentUser, require_permission
from app.modules.auth.models import User

router = APIRouter(prefix="/assistant", tags=["assistant"])
Db = Annotated[Session, Depends(get_db)]


def get_llm() -> LlmClient | None:
    """The configured model, or None when the assistant is off. Tests override this."""
    return llm_from_settings(get_settings())


Llm = Annotated[LlmClient | None, Depends(get_llm)]


@router.get("/status", response_model=AssistantStatus)
def assistant_status(user: CurrentUser, llm: Llm) -> AssistantStatus:
    """Whether the assistant is on, which model it uses and which tools your role may use."""
    return AssistantStatus(
        enabled=llm is not None,
        model=llm.model if llm else None,
        tools=[tool.name for tool in available_tools(user)],
    )


@router.post(
    "/ask",
    response_model=AssistantAnswer,
    responses={
        401: {"description": "Not signed in"},
        429: {"description": "Too many questions"},
        502: {"description": "The model answered something unusable"},
        503: {"description": "The assistant is off or the model cannot be reached"},
    },
)
@limiter.limit(assistant_limit)
def ask(request: Request, body: AskRequest, user: CurrentUser, db: Db, llm: Llm) -> AssistantAnswer:
    """Answer a question about the simulated data with read-only tools.

    Requests to change data and SQL are refused before the model is called. Every number in
    the answer is checked against the tool results; if one does not match, a fixed template
    built from those results is returned instead (`fallback: true`). The citations come from
    the tools. A small local model on a CPU can take one to two minutes.
    """
    try:
        return service.ask(
            db,
            user,
            body.question,
            llm,
            ip=request.client.host if request.client else None,
            agent=request.headers.get("user-agent"),
        )
    except service.AssistantOffError as error:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(error)) from None
    except LlmUnavailableError as error:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, f"The model cannot be reached: {error}"
        ) from None
    except LlmError as error:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"The model failed: {error}") from None


@router.post(
    "/summary",
    response_model=ExecutiveSummary,
    responses={404: {"description": "Unknown vessel"}, 422: {"description": "Invalid period"}},
)
@limiter.limit(assistant_limit)
def executive_summary(
    request: Request,
    body: SummaryRequest,
    user: Annotated[User, require_permission("dashboard:read")],
    db: Db,
    llm: Llm,
) -> ExecutiveSummary:
    """A short summary of the dashboard KPIs for a period, fleet or one vessel.

    Always answers: with the model's wording when every number in it matches the KPIs, else
    with fixed sentences built from them (`source`, `reason`). Cost figures stay hidden from
    roles without costs:read. The data is simulated.
    """
    try:
        return summary.summarize(
            db,
            user,
            body.model_dump(mode="json", exclude_none=True),
            llm,
            ip=request.client.host if request.client else None,
            agent=request.headers.get("user-agent"),
        )
    except ToolRefusedError as error:
        code = status.HTTP_404_NOT_FOUND if error.code == "not_found" else 422
        raise HTTPException(code, error.message) from None
