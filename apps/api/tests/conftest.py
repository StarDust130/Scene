from collections.abc import Callable, Iterator
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema, DropSchema

from scene_api.config import Settings
from scene_api.main import create_app

API_ROOT = Path(__file__).resolve().parents[1]
ALEMBIC_INI = API_ROOT / "alembic.ini"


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
    url = make_url(test_database_url)
    schema = f"scene_pytest_{uuid4().hex}"
    engine = create_engine(url)
    try:
        with engine.begin() as connection:
            connected_database = connection.scalar(text("SELECT current_database()"))
            if connected_database != url.database:
                raise RuntimeError("Connected database differs from the configured test database")
            connection.execute(CreateSchema(schema))
        try:
            yield url.update_query_dict({"options": f"-csearch_path={schema}"})
        finally:
            with engine.begin() as connection:
                connection.execute(DropSchema(schema, cascade=True))
    finally:
        engine.dispose()


@pytest.fixture(scope="session")
def alembic_config(isolated_database_url: URL) -> Config:
    config = Config(str(ALEMBIC_INI))
    config.attributes["database_url"] = isolated_database_url
    return config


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
def app_factory(test_settings: Settings) -> Callable[[], FastAPI]:
    def factory() -> FastAPI:
        return create_app(test_settings)

    return factory


@pytest.fixture
def client(app_factory: Callable[[], FastAPI]) -> Iterator[TestClient]:
    with TestClient(app_factory(), raise_server_exceptions=False) as test_client:
        yield test_client
