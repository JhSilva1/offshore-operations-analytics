"""Role-based access on real endpoints, and the audit record of each change."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.cli import DEMO_USERS, create_demo_users
from app.modules.audit.models import AuditLog
from app.modules.auth.models import User

pytestmark = pytest.mark.integration

PASSWORD = "demo password 2026"
EMAIL = {role: email for email, _, role in DEMO_USERS}


@pytest.fixture
def demo(db: Session) -> dict[str, User]:
    create_demo_users(db, PASSWORD)
    return {
        role: db.scalars(select(User).where(User.email == email)).one()
        for role, email in EMAIL.items()
    }


def _headers(client: TestClient, role: str) -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/token", data={"username": EMAIL[role], "password": PASSWORD}
    )
    assert response.status_code == 200, response.text
    client.cookies.clear()
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.mark.parametrize(
    ("role", "expected"),
    [
        ("Administrator", 200),
        ("Operations Manager", 403),
        ("Maintenance Analyst", 403),
        ("Data Analyst", 403),
        ("Viewer", 403),
    ],
)
def test_only_administrators_list_users(client, demo, role, expected) -> None:
    response = client.get("/api/v1/users", headers=_headers(client, role))
    assert response.status_code == expected
    if expected == 403:
        assert response.json() == {"detail": "Your role does not have the permission users:read"}


def test_anonymous_request_is_401_not_403(client, demo) -> None:
    assert client.get("/api/v1/users").status_code == 401


def test_viewer_cannot_change_users(client, demo) -> None:
    response = client.patch(
        f"/api/v1/users/{demo['Viewer'].id}",
        json={"role": "Administrator"},
        headers=_headers(client, "Viewer"),
    )
    assert response.status_code == 403
    assert response.json()["detail"].endswith("users:write")


def test_role_change_is_applied_and_audited(client, demo, db) -> None:
    admin = _headers(client, "Administrator")
    target = demo["Viewer"]
    response = client.patch(
        f"/api/v1/users/{target.id}", json={"role": "Data Analyst"}, headers=admin
    )
    assert response.status_code == 200
    assert response.json()["role"] == "Data Analyst"
    entry = db.scalars(select(AuditLog).where(AuditLog.action == "UPDATE")).one()
    assert (entry.user_id, entry.entity_type, entry.entity_id) == (
        demo["Administrator"].id,
        "user",
        target.id,
    )
    assert entry.changes == {"role": {"before": "Viewer", "after": "Data Analyst"}}


def test_new_role_takes_effect_on_the_next_request(client, demo) -> None:
    viewer = _headers(client, "Viewer")
    assert client.get("/api/v1/users", headers=viewer).status_code == 403
    admin = _headers(client, "Administrator")
    client.patch(
        f"/api/v1/users/{demo['Viewer'].id}", json={"role": "Administrator"}, headers=admin
    )
    assert client.get("/api/v1/users", headers=viewer).status_code == 200  # same token


def test_deactivated_user_loses_access_at_once(client, demo) -> None:
    analyst = _headers(client, "Data Analyst")
    admin = _headers(client, "Administrator")
    client.patch(
        f"/api/v1/users/{demo['Data Analyst'].id}", json={"is_active": False}, headers=admin
    )
    assert client.get("/api/v1/auth/me", headers=analyst).status_code == 401


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"is_active": False}, "You cannot deactivate your own account"),
        ({"role": "Viewer"}, "You cannot remove your own Administrator role"),
    ],
)
def test_administrator_cannot_lock_themselves_out(client, demo, change, message) -> None:
    admin = _headers(client, "Administrator")
    response = client.patch(f"/api/v1/users/{demo['Administrator'].id}", json=change, headers=admin)
    assert response.status_code == 422
    assert response.json() == {"detail": message}


def test_unknown_role_and_unknown_user(client, demo) -> None:
    admin = _headers(client, "Administrator")
    bad_role = client.patch(
        f"/api/v1/users/{demo['Viewer'].id}", json={"role": "Captain"}, headers=admin
    )
    assert bad_role.status_code == 422
    assert (
        client.patch("/api/v1/users/999999", json={"is_active": True}, headers=admin).status_code
        == 404
    )


def test_unlock_clears_a_lock(client, demo, db) -> None:
    from datetime import UTC, datetime, timedelta

    viewer = demo["Viewer"]
    viewer.locked_until = datetime.now(UTC) + timedelta(minutes=10)
    viewer.failed_login_count = 3
    db.commit()
    admin = _headers(client, "Administrator")
    response = client.patch(f"/api/v1/users/{viewer.id}", json={"unlock": True}, headers=admin)
    assert response.status_code == 200
    assert response.json()["locked_until"] is None
    assert (
        client.post(
            "/api/v1/auth/token", data={"username": EMAIL["Viewer"], "password": PASSWORD}
        ).status_code
        == 200
    )
