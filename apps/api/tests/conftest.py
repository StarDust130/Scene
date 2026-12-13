from collections.abc import Callable, Iterator

import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.testclient import TestClient
from postgres_schema import isolated_schema, migration_config
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session

from scene_api.config import Settings
from scene_api.main import create_app


@pytest.fixture(scope="session")
def test_settings() -> Settings:
    """Load the test environment. Settings rejects non-test database names."""
    return Settings(app_env="test")


@pytest.fixture(scope="session")
def test_database_url(test_settings: Settings) -> str:
    return test_settings.effective_database_url


@pytest.fixture(scope="session")
def isolated_database_url(test_database_url: str) -> Iterator[URL]:
    """Give each test run its own schema without changing existing schemas."""
    with isolated_schema(test_database_url) as url:
        yield url


@pytest.fixture(scope="session")
def alembic_config(isolated_database_url: URL) -> Config:
    return migration_config(isolated_database_url)


@pytest.fixture(scope="session")
def migrated_database(alembic_config: Config) -> None:
    command.upgrade(alembic_config, "head")


@pytest.fixture(scope="session")
def db_engine(migrated_database: None, isolated_database_url: URL) -> Iterator[Engine]:
    engine = create_engine(isolated_database_url, pool_pre_ping=True)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def db_session(db_engine: Engine) -> Iterator[Session]:
    """A session whose work is always rolled back, isolating every test."""
    connection = db_engine.connect()
    transaction = connection.begin()
    session = Session(
        bind=connection,
        expire_on_commit=False,
        join_transaction_mode="create_savepoint",
    )
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def app_factory(test_settings: Settings, db_engine: Engine) -> Callable[[], FastAPI]:
    def factory() -> FastAPI:
        return create_app(
            test_settings.model_copy(
                update={
                    "test_database_url": db_engine.url.render_as_string(hide_password=False),
                }
            )
        )

    return factory


@pytest.fixture
def client(app_factory: Callable[[], FastAPI]) -> Iterator[TestClient]:
    with TestClient(app_factory(), raise_server_exceptions=False) as test_client:
        yield test_client


@pytest.fixture
def clean_auth_limits(db_engine: Engine) -> None:
    with db_engine.begin() as connection:
        connection.execute(text("DELETE FROM auth_limits"))
