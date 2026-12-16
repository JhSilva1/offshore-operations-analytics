"""Health check endpoint.

Used by Docker Compose, CI and, later, Azure to know whether the API can serve requests.
Returns 200 when the database answers and 503 when it does not.
"""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.session import database_is_reachable, get_db

router = APIRouter(prefix="/health", tags=["health"])


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    database: Literal["ok", "unavailable"]


@router.get(
    "",
    response_model=HealthResponse,
    responses={
        503: {
            "model": HealthResponse,
            "description": "Database unavailable",
            "content": {
                "application/json": {"example": {"status": "degraded", "database": "unavailable"}}
            },
        }
    },
)
def health(response: Response, db: Annotated[Session, Depends(get_db)]) -> HealthResponse:
    if database_is_reachable(db):
        return HealthResponse(status="ok", database="ok")
    response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return HealthResponse(status="degraded", database="unavailable")
