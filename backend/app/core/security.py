"""Password hashing (Argon2id) and access tokens (JWT, HS256).

Passwords are never stored or logged: only their Argon2 hash. A token proves who the user
is until it expires; the API still checks on every request that the user exists and is
active, so deactivating a user cuts access at once.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import lru_cache

import jwt
from pwdlib import PasswordHash

from app.core.config import Settings

_hasher = PasswordHash.recommended()  # Argon2id with the library's current parameters


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return _hasher.verify(password, password_hash)


@lru_cache
def _dummy_hash() -> str:
    return _hasher.hash("not-a-real-password-only-used-to-spend-the-same-time")


def spend_verify_time(password: str) -> None:
    """Run one hash check against a dummy hash. Used when the e-mail does not exist, so the
    response takes as long as for a real account and does not reveal which e-mails exist."""
    _hasher.verify(password, _dummy_hash())


class InvalidTokenError(Exception):
    """The token is missing, malformed, expired or not signed with our key."""


@dataclass(frozen=True)
class AccessToken:
    token: str
    expires_at: datetime


@dataclass(frozen=True)
class TokenClaims:
    user_id: int
    role: str
    expires_at: datetime


def create_access_token(
    user_id: int, role: str, settings: Settings, now: datetime | None = None
) -> AccessToken:
    issued = now or datetime.now(UTC)
    expires = issued + timedelta(minutes=settings.jwt_access_token_expire_minutes)
    payload = {
        "sub": str(user_id),
        "role": role,
        "type": "access",
        "iat": issued,
        "exp": expires,
        "jti": uuid.uuid4().hex,  # unique id, useful later for revocation lists
    }
    token = jwt.encode(payload, settings.require_jwt_secret(), algorithm=settings.jwt_algorithm)
    return AccessToken(token=token, expires_at=expires)


def decode_access_token(token: str, settings: Settings) -> TokenClaims:
    try:
        payload = jwt.decode(
            token,
            settings.require_jwt_secret(),
            algorithms=[settings.jwt_algorithm],  # fixed list: "none" or RS256 are refused
            options={"require": ["exp", "iat", "sub"]},
        )
    except jwt.PyJWTError as error:
        raise InvalidTokenError(str(error)) from error
    if payload.get("type") != "access" or not str(payload["sub"]).isdigit():
        raise InvalidTokenError("not an access token")
    return TokenClaims(
        user_id=int(payload["sub"]),
        role=str(payload.get("role", "")),
        expires_at=datetime.fromtimestamp(payload["exp"], UTC),
    )
