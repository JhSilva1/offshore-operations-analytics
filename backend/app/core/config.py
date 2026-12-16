"""Application settings, read from environment variables and the root .env file.

Every setting has a type. If a required value is missing or has the wrong type,
the application refuses to start instead of failing later at runtime.
"""

from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
from sqlalchemy import URL

# backend/app/core/config.py -> repository root is three levels above "app"
REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",  # .env also holds variables for other services
    )

    app_env: str = "development"
    log_level: str = "INFO"

    postgres_db: str
    postgres_user: str
    postgres_password: SecretStr  # never printed in logs or error messages
    postgres_host: str = "localhost"
    postgres_port: int = 5432

    # Comma-separated in .env, e.g. CORS_ORIGINS=http://localhost:5173,http://localhost:8080
    # NoDecode: read the raw string instead of expecting JSON, then split it below.
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:5173"]

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @property
    def database_url(self) -> URL:
        """Build the SQLAlchemy URL. URL.create escapes special characters in the password."""
        return URL.create(
            drivername="postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )


@lru_cache
def get_settings() -> Settings:
    """Return one shared Settings instance (read the environment only once)."""
    return Settings()
