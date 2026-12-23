"""Application settings, read from environment variables and the root .env file.

Every setting has a type. If a required value is missing or has the wrong type,
the application refuses to start instead of failing later at runtime.
"""

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, SecretStr, field_validator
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

    # Authentication (phase 4). Needed by the API only: migrations and the ETL run without it.
    jwt_secret_key: SecretStr | None = None
    jwt_algorithm: Literal["HS256"] = "HS256"
    jwt_access_token_expire_minutes: int = Field(default=60, ge=5, le=1440)
    # Secure cookies are sent only over HTTPS; browsers also allow them on http://localhost.
    auth_cookie_secure: bool = True
    login_rate_limit: str = "5/minute"  # per client IP, on the login endpoints
    # Password of the least-privilege database role ooad_api used by the running API (ADR-0010).
    # Only `python -m app.cli set-api-db-password` and docker-compose.yml read it.
    postgres_api_password: SecretStr | None = None
    # Password of the read-only role ooad_readonly used by Power BI (migration 0006). Only
    # `python -m app.cli set-readonly-db-password` reads it; the API never connects with it.
    postgres_readonly_password: SecretStr | None = None
    # Shared password of the demo accounts created by `python -m app.cli create-demo-users`.
    demo_users_password: SecretStr | None = None

    # Assistant (phase 6, ADR-0012 decision D17): any OpenAI-compatible chat endpoint. Empty
    # LLM_BASE_URL leaves the assistant off. Local Ollama: http://localhost:11434/v1 (or
    # http://host.docker.internal:11434/v1 from the backend container). Hosted free tiers need
    # LLM_API_KEY. The model gets only the results of read-only tools, never the database.
    llm_base_url: str | None = None
    llm_model: str = "qwen3:4b-instruct"
    llm_api_key: SecretStr | None = None
    llm_timeout_seconds: float = Field(default=120, gt=0, le=600)  # small local models are slow
    llm_max_tokens: int = Field(default=600, ge=64, le=8192)  # longest reply the model may write
    assistant_rate_limit: str = "10/minute"  # per client IP, on POST /assistant/ask

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @field_validator("llm_base_url", mode="before")
    @classmethod
    def _check_llm_url(cls, value: object) -> object:
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        if isinstance(value, str):
            url = value.strip().rstrip("/")
            if not url.startswith(("http://", "https://")):
                raise ValueError("LLM_BASE_URL must start with http:// or https://")
            return url
        return value

    def require_jwt_secret(self) -> str:
        """The signing key, or a clear error if it is missing or weak (checked at API start)."""
        value = self.jwt_secret_key.get_secret_value() if self.jwt_secret_key else ""
        if len(value) < 32 or "change-me" in value:
            raise RuntimeError(
                "JWT_SECRET_KEY is missing or weak. Set at least 32 random characters in .env: "
                'python -c "import secrets; print(secrets.token_urlsafe(64))"'
            )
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
