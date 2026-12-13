from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

Environment = Literal["development", "test", "production"]
LOG_LEVELS = frozenset({"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"})
ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    """Typed application settings loaded from the environment and local .env file."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        hide_input_in_errors=True,
    )

    app_env: Environment = "development"
    database_url: str | None = Field(default=None, repr=False)
    test_database_url: str | None = Field(default=None, repr=False)
    cors_origins: list[str] = Field(default_factory=list)
    log_level: str = "INFO"
    jwt_secret: SecretStr | None = None
    omdb_api_key: SecretStr | None = None
    omdb_daily_budget: int = Field(default=50, ge=0, le=500)
    omdb_cache_days: int = Field(default=30, ge=0, le=365)
    demo_auth_enabled: bool = False
    demo_max_tickets_per_booking: int = Field(default=4, ge=1, le=1_000_000)
    demo_max_active_tickets_per_user: int = Field(default=8, ge=1, le=1_000_000)
    demo_max_active_tickets_per_event: int = Field(default=20, ge=1, le=1_000_000)
    demo_max_event_inventory_percent: int = Field(default=20, ge=1, le=99)
    demo_booking_ttl_minutes: int = Field(default=30, ge=1, le=1440)
    message_central_customer_id: str = Field(default="", repr=False)
    message_central_auth_token: SecretStr | None = None

    @field_validator("demo_auth_enabled", mode="before")
    @classmethod
    def validate_demo_flag(cls, value: object) -> bool:
        if value is True or value == "true":
            return True
        if value is False or value == "false":
            return False
        raise ValueError("DEMO_AUTH_ENABLED must be true or false")

    @field_validator("database_url", "test_database_url")
    @classmethod
    def validate_database_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        try:
            url = make_url(value)
        except ArgumentError as exc:
            raise ValueError("Database URLs must be valid SQLAlchemy URLs") from exc
        if url.drivername != "postgresql+psycopg":
            raise ValueError("Database URLs must use the postgresql+psycopg driver")
        if not url.database:
            raise ValueError("Database URLs must include a database name")
        return value

    @field_validator("log_level", mode="before")
    @classmethod
    def normalize_log_level(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("LOG_LEVEL must be a string")
        level = value.upper()
        if level not in LOG_LEVELS:
            raise ValueError(f"LOG_LEVEL must be one of {sorted(LOG_LEVELS)}")
        return level

    @model_validator(mode="after")
    def validate_environment(self) -> Self:
        if self.app_env == "test":
            if not self.test_database_url:
                raise ValueError("TEST_DATABASE_URL is required when APP_ENV=test")
            test_url = make_url(self.test_database_url)
            test_database_name = test_url.database or ""
            if "dbname" in test_url.query:
                raise ValueError("TEST_DATABASE_URL must not override dbname in the query")
            if not test_database_name.endswith("_test"):
                raise ValueError("TEST_DATABASE_URL database name must end with '_test'")
            if self.database_url and make_url(self.database_url).database == test_database_name:
                raise ValueError("DATABASE_URL and TEST_DATABASE_URL must differ")
        elif not self.database_url:
            raise ValueError("DATABASE_URL is required")

        if self.app_env == "production" and (
            self.jwt_secret is None or not self.jwt_secret.get_secret_value().strip()
        ):
            raise ValueError("JWT_SECRET is required in production")

        if self.jwt_secret is not None:
            key = self.jwt_secret.get_secret_value()
            if key and (len(key.encode()) < 32 or len(set(key)) < 12):
                raise ValueError("JWT_SECRET must be a randomly generated key of at least 32 bytes")

        return self

    @property
    def effective_database_url(self) -> str:
        """Use the dedicated test database whenever the app runs in test mode."""
        if self.app_env == "test":
            if self.test_database_url is None:
                raise RuntimeError("TEST_DATABASE_URL is not configured")
            return self.test_database_url
        if self.database_url is None:
            raise RuntimeError("DATABASE_URL is not configured")
        return self.database_url


@lru_cache
def get_settings() -> Settings:
    return Settings()
