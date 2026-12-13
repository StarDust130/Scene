from secrets import token_urlsafe
from typing import Any

import pytest
from pydantic import ValidationError

from scene_api.config import Settings

DEV_DATABASE_URL = "postgresql+psycopg://scene:scene_dev_only@127.0.0.1:5433/scene"
TEST_DATABASE_URL = "postgresql+psycopg://scene:scene_dev_only@127.0.0.1:5433/scene_test"
SETTINGS_ENV_VARS = (
    "APP_ENV",
    "DATABASE_URL",
    "TEST_DATABASE_URL",
    "CORS_ORIGINS",
    "LOG_LEVEL",
    "JWT_SECRET",
)


@pytest.fixture(autouse=True)
def clear_settings_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in SETTINGS_ENV_VARS:
        monkeypatch.delenv(name, raising=False)


def make_settings(**overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "app_env": "development",
        "database_url": DEV_DATABASE_URL,
        "test_database_url": TEST_DATABASE_URL,
        "cors_origins": ["http://localhost:5173"],
        "log_level": "INFO",
        "_env_file": None,
    }
    values.update(overrides)
    return Settings(**values)


def test_development_uses_the_development_database() -> None:
    settings = make_settings()

    assert settings.effective_database_url == DEV_DATABASE_URL


def test_test_environment_uses_the_test_database() -> None:
    settings = make_settings(app_env="test")

    assert settings.effective_database_url == TEST_DATABASE_URL


def test_test_environment_requires_a_test_database() -> None:
    with pytest.raises(ValidationError, match="TEST_DATABASE_URL"):
        make_settings(app_env="test", test_database_url=None)


def test_test_database_name_must_be_dedicated_to_tests() -> None:
    with pytest.raises(ValidationError, match="end with '_test'"):
        make_settings(app_env="test", test_database_url=DEV_DATABASE_URL)


def test_test_and_development_databases_must_differ() -> None:
    with pytest.raises(ValidationError, match="must differ"):
        make_settings(
            app_env="test",
            database_url=TEST_DATABASE_URL,
            test_database_url=TEST_DATABASE_URL,
        )


def test_test_database_cannot_override_the_database_name_in_connection_options() -> None:
    with pytest.raises(ValidationError, match="dbname"):
        make_settings(
            app_env="test",
            test_database_url=f"{TEST_DATABASE_URL}?dbname=scene",
        )


def test_settings_repr_hides_database_credentials() -> None:
    settings = make_settings()

    assert "scene_dev_only" not in repr(settings)


def test_rejects_non_postgresql_database_urls() -> None:
    with pytest.raises(ValidationError, match="postgresql\\+psycopg"):
        make_settings(database_url="sqlite:///scene.db")


def test_rejects_postgresql_urls_without_the_psycopg_driver() -> None:
    with pytest.raises(ValidationError, match="postgresql\\+psycopg"):
        make_settings(database_url="postgresql://scene:secret@localhost:5432/scene")


def test_production_requires_a_jwt_secret() -> None:
    with pytest.raises(ValidationError, match="JWT_SECRET"):
        make_settings(app_env="production", jwt_secret=None)


def test_production_secret_is_not_revealed_by_repr() -> None:
    key = token_urlsafe(48)
    settings = make_settings(app_env="production", jwt_secret=key)

    assert settings.jwt_secret is not None
    assert settings.jwt_secret.get_secret_value() == key
    assert key not in repr(settings)


def test_production_rejects_short_signing_keys() -> None:
    with pytest.raises(ValidationError, match="JWT_SECRET"):
        make_settings(app_env="production", jwt_secret="too-short")
