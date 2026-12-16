"""Sign-in endpoints against the real schema (throwaway database ooad_test_schema).

Each test runs inside a transaction that is rolled back, so users created here disappear.
"""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.cli import DEMO_USERS, create_demo_users
from app.core.config import get_settings
from app.core.rate_limit import limiter
from app.core.security import create_access_token
from app.db.session import get_db
from app.domain.auth import MAX_FAILED_ATTEMPTS
from app.main import create_app
from app.modules.audit.models import AuditLog
from app.modules.auth import service
from app.modules.auth.dependencies import SESSION_COOKIE
from app.modules.auth.models import User

pytestmark = pytest.mark.integration

PASSWORD = "correct horse battery"
CLIENT = service.ClientInfo(ip_address="10.0.0.1", user_agent="pytest")


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    app = create_app()

    def _session() -> Iterator[Session]:
        yield db

    app.dependency_overrides[get_db] = _session
    limiter.reset()
    limiter.enabled = True
    # https: the session cookie is Secure, so the test client sends it only over HTTPS
    with TestClient(app, base_url="https://testserver") as test_client:
        yield test_client
    limiter.reset()


@pytest.fixture
def user(db: Session) -> User:
    created = service.create_user(db, "Ana.Souza@Example.com", "Ana Souza", PASSWORD, "Viewer")
    db.commit()
    return created


def _login(client: TestClient, email: str, password: str):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def _audit(db: Session, action: str) -> list[AuditLog]:
    return list(db.scalars(select(AuditLog).where(AuditLog.action == action)))


def test_login_sets_a_protected_session_cookie(client, user) -> None:
    response = _login(client, "ana.souza@example.com", PASSWORD)
    assert response.status_code == 200
    body = response.json()
    assert body["user"]["email"] == "ana.souza@example.com"
    assert body["user"]["role"] == "Viewer"
    assert "vessels:read" in body["user"]["permissions"]
    assert "vessels:write" not in body["user"]["permissions"]
    assert "access_token" not in body  # the web app never sees the token
    cookie = response.headers["set-cookie"]
    max_age = f"Max-Age={get_settings().jwt_access_token_expire_minutes * 60}"
    for flag in ("HttpOnly", "Secure", "SameSite=strict", "Path=/api", max_age):
        assert flag in cookie, flag


def test_session_cookie_identifies_the_user(client, user) -> None:
    _login(client, "ana.souza@example.com", PASSWORD)
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 200
    assert response.json()["full_name"] == "Ana Souza"


def test_bearer_token_from_the_token_endpoint_works(client, user) -> None:
    token = client.post(
        "/api/v1/auth/token", data={"username": "ana.souza@example.com", "password": PASSWORD}
    )
    assert token.status_code == 200
    assert token.json()["token_type"] == "bearer"
    client.cookies.clear()
    headers = {"Authorization": f"Bearer {token.json()['access_token']}"}
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200


def test_me_without_credentials_is_401(client) -> None:
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_wrong_password_and_unknown_email_get_the_same_answer(client, user, db) -> None:
    wrong = _login(client, "ana.souza@example.com", "wrong password here")
    unknown = _login(client, "nobody@example.com", "wrong password here")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json() == {"detail": "Invalid email or password"}
    reasons = sorted(entry.changes["reason"] for entry in _audit(db, "LOGIN_FAILED"))
    assert reasons == ["unknown_email", "wrong_password"]


def test_successful_login_is_audited(client, user, db) -> None:
    _login(client, "ana.souza@example.com", PASSWORD)
    entries = _audit(db, "LOGIN")
    assert [entry.user_id for entry in entries] == [user.id]
    db.refresh(user)
    assert user.last_login_at is not None


def test_five_wrong_passwords_lock_the_account(client, user, db) -> None:
    limiter.enabled = False  # isolate the account lockout from the per-IP rate limit
    for _ in range(MAX_FAILED_ATTEMPTS):
        assert _login(client, "ana.souza@example.com", "wrong password here").status_code == 401
    db.refresh(user)
    assert user.locked_until is not None
    # Even the right password is refused while the account is locked.
    assert _login(client, "ana.souza@example.com", PASSWORD).status_code == 401
    assert _audit(db, "LOGIN_FAILED")[-1].changes["reason"] == "locked"


def test_lock_expires_after_fifteen_minutes(user, db) -> None:
    now = datetime.now(UTC)
    for _ in range(MAX_FAILED_ATTEMPTS):
        with pytest.raises(service.AuthenticationError):
            service.login(db, user.email, "wrong password here", CLIENT, get_settings(), now)
    later = now + timedelta(minutes=15, seconds=1)
    result = service.login(db, user.email, PASSWORD, CLIENT, get_settings(), later)
    assert result.user.id == user.id
    db.refresh(user)
    assert (user.failed_login_count, user.locked_until) == (0, None)


def test_sixth_login_attempt_in_a_minute_gets_429(client, user) -> None:
    for _ in range(5):
        assert _login(client, "ana.souza@example.com", "wrong password here").status_code == 401
    blocked = _login(client, "ana.souza@example.com", PASSWORD)
    assert blocked.status_code == 429
    assert blocked.headers["retry-after"] == "60"


def test_inactive_user_cannot_sign_in_or_use_an_old_token(client, user, db) -> None:
    token = create_access_token(user.id, "Viewer", get_settings())
    user.is_active = False
    db.commit()
    assert _login(client, "ana.souza@example.com", PASSWORD).status_code == 401
    headers = {"Authorization": f"Bearer {token.token}"}
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401


def test_expired_token_is_401(client, user) -> None:
    old = create_access_token(
        user.id, "Viewer", get_settings(), datetime.now(UTC) - timedelta(hours=2)
    )
    headers = {"Authorization": f"Bearer {old.token}"}
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401


def test_logout_removes_the_cookie(client, user, db) -> None:
    _login(client, "ana.souza@example.com", PASSWORD)
    response = client.post("/api/v1/auth/logout")
    assert response.status_code == 204
    assert f'{SESSION_COOKIE}=""' in response.headers["set-cookie"]
    assert client.get("/api/v1/auth/me").status_code == 401
    assert [entry.user_id for entry in _audit(db, "LOGOUT")] == [user.id]


@pytest.mark.parametrize(
    ("email", "password", "role", "message"),
    [
        ("new@example.com", "short", "Viewer", "at least 12 characters"),
        ("ANA.SOUZA@example.com", PASSWORD, "Viewer", "already exists"),
        ("new@example.com", PASSWORD, "Captain", "does not exist"),
        ("not-an-email", PASSWORD, "Viewer", "not valid"),
    ],
)
def test_user_creation_rules(db, user, email, password, role, message) -> None:
    with pytest.raises(service.UserCreationError, match=message):
        service.create_user(db, email, "New Person", password, role)


def test_password_is_stored_only_as_a_hash(user) -> None:
    assert user.password_hash.startswith("$argon2id$")
    assert PASSWORD not in user.password_hash


def test_demo_users_one_per_role_and_idempotent(client, db) -> None:
    created = create_demo_users(db, "demo password 2026")
    assert len(created) == len(DEMO_USERS) == 5
    assert create_demo_users(db, "demo password 2026") == []
    roles = {
        email: db.scalars(select(User).where(User.email == email)).one().role.name
        for email, _, _ in DEMO_USERS
    }
    assert sorted(roles.values()) == sorted(role for _, _, role in DEMO_USERS)
    assert _login(client, "demo.viewer@ooad.example", "demo password 2026").status_code == 200
