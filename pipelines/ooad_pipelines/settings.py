"""Database settings for the ETL, read from environment variables and the root .env file.

Same variable names as the backend (POSTGRES_*). The ETL runs on the host machine, so it uses
POSTGRES_HOST and POSTGRES_PORT as written in .env (for example localhost:5433).
"""

from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# pipelines/ooad_pipelines/settings.py -> repository root is two levels above the package
REPO_ROOT = Path(__file__).resolve().parents[2]


class DatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",  # .env also holds variables for other services
    )

    postgres_db: str
    postgres_user: str
    postgres_password: SecretStr  # never printed in logs or error messages
    postgres_host: str = "localhost"
    postgres_port: int = 5432

    def connect_kwargs(self, dbname: str | None = None) -> dict[str, object]:
        """Keyword arguments for psycopg.connect(); psycopg escapes the values itself."""
        return {
            "host": self.postgres_host,
            "port": self.postgres_port,
            "dbname": dbname or self.postgres_db,
            "user": self.postgres_user,
            "password": self.postgres_password.get_secret_value(),
            "connect_timeout": 5,
        }
