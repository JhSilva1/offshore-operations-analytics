"""FastAPI application entry point.

Run locally (from the backend folder):  uv run uvicorn app.main:app --reload
Interactive API docs:                    http://localhost:8000/docs
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi.errors import RateLimitExceeded

from app.core.config import get_settings
from app.core.rate_limit import limiter, rate_limit_exceeded
from app.modules.alerts.router import router as alerts_router
from app.modules.assistant.router import router as assistant_router
from app.modules.audit.router import router as audit_router
from app.modules.auth.router import router as auth_router
from app.modules.auth.user_router import router as user_router
from app.modules.costs.router import router as costs_router
from app.modules.dashboard.router import router as dashboard_router
from app.modules.equipment.router import router as equipment_router
from app.modules.fleet.router import router as fleet_router
from app.modules.fuel.router import router as fuel_router
from app.modules.health.router import router as health_router
from app.modules.hse.router import router as hse_router
from app.modules.maintenance.router import router as maintenance_router
from app.modules.missions.router import router as missions_router

API_V1_PREFIX = "/api/v1"
# Every router of the API, in one list: the app includes them all, and a test checks that each
# endpoint is public on purpose or requires a permission (tests/api/test_route_permissions.py).
ROUTERS = [
    health_router,
    auth_router,
    user_router,
    dashboard_router,
    fleet_router,
    equipment_router,
    maintenance_router,
    missions_router,
    alerts_router,
    audit_router,
    hse_router,
    fuel_router,
    costs_router,
    assistant_router,
]


def create_app() -> FastAPI:
    # Fail at start, with a clear message, instead of at the first login.
    get_settings().require_jwt_secret()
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
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded)
    for router in ROUTERS:
        app.include_router(router, prefix=API_V1_PREFIX)
    return app


app = create_app()
