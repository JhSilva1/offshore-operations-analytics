"""Password hashing and access tokens."""

from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.core.config import Settings
from app.core.security import (
    InvalidTokenError,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)

KEY = "unit-test-key-" + "k" * 40


def _settings(key: str | None = KEY) -> Settings:
    return Settings(postgres_db="x", postgres_user="x", postgres_password="x", jwt_secret_key=key)


def test_password_hash_is_argon2_and_verifies() -> None:
    hashed = hash_password("correct horse battery")
    assert hashed.startswith("$argon2id$")
    assert "correct horse battery" not in hashed
    assert verify_password("correct horse battery", hashed)
    assert not verify_password("wrong password!!", hashed)


def test_same_password_gives_different_hashes() -> None:
    assert hash_password("correct horse battery") != hash_password("correct horse battery")


def test_token_round_trip() -> None:
    now = datetime.now(UTC).replace(microsecond=0)
    token = create_access_token(7, "Viewer", _settings(), now)
    assert token.expires_at == now + timedelta(minutes=_settings().jwt_access_token_expire_minutes)
    claims = decode_access_token(token.token, _settings())
    assert (claims.user_id, claims.role, claims.expires_at) == (7, "Viewer", token.expires_at)


def test_expired_token_is_refused() -> None:
    old = datetime.now(UTC) - timedelta(hours=2)
    token = create_access_token(7, "Viewer", _settings(), old)
    with pytest.raises(InvalidTokenError):
        decode_access_token(token.token, _settings())


def test_token_signed_with_another_key_is_refused() -> None:
    token = create_access_token(7, "Viewer", _settings("another-key-" + "z" * 40))
    with pytest.raises(InvalidTokenError):
        decode_access_token(token.token, _settings())


def test_unsigned_token_is_refused() -> None:
    now = datetime.now(UTC)
    payload = {"sub": "7", "type": "access", "iat": now, "exp": now + timedelta(hours=1)}
    unsigned = jwt.encode(payload, key=None, algorithm="none")
    with pytest.raises(InvalidTokenError):
        decode_access_token(unsigned, _settings())


def test_token_of_another_type_is_refused() -> None:
    now = datetime.now(UTC)
    payload = {"sub": "7", "type": "refresh", "iat": now, "exp": now + timedelta(hours=1)}
    other = jwt.encode(payload, KEY, algorithm="HS256")
    with pytest.raises(InvalidTokenError):
        decode_access_token(other, _settings())


@pytest.mark.parametrize("key", [None, "change-me", "short-key", "change-me" + "x" * 40])
def test_missing_or_weak_signing_key_stops_the_api(key: str | None) -> None:
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        _settings(key).require_jwt_secret()
