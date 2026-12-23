"""Every endpoint must be public on purpose, or require sign-in, or require a permission.

A new endpoint that forgets its permission check makes this test fail.
"""

from fastapi.routing import APIRoute

from app.main import API_V1_PREFIX, ROUTERS
from app.modules.auth.dependencies import get_current_user

PUBLIC = {
    ("GET", "/api/v1/health"),
    ("POST", "/api/v1/auth/login"),
    ("POST", "/api/v1/auth/token"),
}
SIGNED_IN_ONLY = {  # every signed-in user may call these
    ("GET", "/api/v1/auth/me"),
    ("POST", "/api/v1/auth/logout"),
    # The assistant: each of its tools checks the permission of its page (ADR-0012, D18).
    ("GET", "/api/v1/assistant/status"),
    ("POST", "/api/v1/assistant/ask"),
}


def _calls(dependant) -> list:
    found = [dependant.call]
    for child in dependant.dependencies:
        found.extend(_calls(child))
    return found


def _routes() -> list[tuple[str, str, list]]:
    routes = []
    for router in ROUTERS:
        for route in router.routes:
            assert isinstance(route, APIRoute)
            for method in route.methods:
                routes.append((method, API_V1_PREFIX + route.path, _calls(route.dependant)))
    assert routes  # an empty list would make the checks below pass for nothing
    return routes


def test_every_endpoint_is_protected_or_public_on_purpose() -> None:
    unprotected = []
    for method, path, calls in _routes():
        permissions = [getattr(call, "required_permission", None) for call in calls]
        if any(permissions) or (method, path) in PUBLIC:
            continue
        if (method, path) in SIGNED_IN_ONLY and get_current_user in calls:
            continue
        unprotected.append(f"{method} {path}")
    assert unprotected == []


def test_public_list_has_no_stale_entries() -> None:
    existing = {(method, path) for method, path, _ in _routes()}
    assert PUBLIC | SIGNED_IN_ONLY <= existing
