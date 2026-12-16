"""Bodies of the user administration endpoints."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class UserAdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: str
    is_active: bool
    last_login_at: datetime | None
    locked_until: datetime | None


class UserUpdate(BaseModel):
    """Fields an administrator may change. Omitted fields stay as they are."""

    role: str | None = Field(default=None, examples=["Data Analyst"])
    is_active: bool | None = Field(default=None, examples=[False])
    unlock: bool = Field(default=False, description="Clear a lock caused by wrong passwords")
