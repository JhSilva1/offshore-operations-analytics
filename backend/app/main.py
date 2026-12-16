"""FastAPI application entry point.

Run locally (from the backend folder):  uv run uvicorn app.main:app --reload
Interactive API docs:                    http://localhost:8000/docs
"""

from fastapi import FastAPI

from app.modules.health.router import router as health_router

API_V1_PREFIX = "/api/v1"


def create_app() -> FastAPI:
    app = FastAPI(
        title="Offshore Operations Analytics Dashboard API",
        version="0.1.0",
        description=(
            "Portfolio project. All data is simulated and has no link to any real company."
        ),
    )
    app.include_router(health_router, prefix=API_V1_PREFIX)
    return app


app = create_app()
