"""Request and response bodies of the auth endpoints."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class LoginRequest(BaseModel):
    email: str = Field(max_length=255, examples=["demo.admin@ooad.example"])
    password: str = Field(max_length=128, examples=["your-password"])


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: str
    permissions: list[str]


class LoginResponse(BaseModel):
    user: UserOut
    expires_at: datetime


class TokenResponse(BaseModel):
    """OAuth2 password flow answer, used by Swagger's Authorize button and API clients."""

    access_token: str
    token_type: str = "bearer"  # noqa: S105 - the OAuth2 token type name
    expires_at: datetime
