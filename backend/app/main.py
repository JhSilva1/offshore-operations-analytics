"""FastAPI application entry point.

Run locally (from the backend folder):  uv run uvicorn app.main:app --reload
Interactive API docs:                    http://localhost:8000/docs
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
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
    # CORS: only the listed frontend origins may call the API from a browser.
    # In Docker the frontend reaches the API through its own /api proxy (same origin),
    # so this matters when the frontend dev server or another tool calls the API directly.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=get_settings().cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )
    app.include_router(health_router, prefix=API_V1_PREFIX)
    return app


app = create_app()
