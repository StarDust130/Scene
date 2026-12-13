from types import SimpleNamespace
from typing import cast

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi import Request
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from scene_api.db.session import get_db_session


class FakeSession:
    def __init__(self) -> None:
        self.closed = False
        self.rolled_back = False

    def close(self) -> None:
        self.closed = True

    def rollback(self) -> None:
        self.rolled_back = True


def request_for(session: FakeSession) -> Request:
    state = SimpleNamespace(session_factory=lambda: session)
    app = SimpleNamespace(state=state)
    return cast(Request, SimpleNamespace(app=app))


def test_engine_connects_to_the_dedicated_test_database(db_engine: Engine) -> None:
    with db_engine.connect() as connection:
        database_name = connection.execute(text("SELECT current_database()")).scalar_one()
        schema_name = connection.execute(text("SELECT current_schema()")).scalar_one()

    assert db_engine.dialect.name == "postgresql"
    assert database_name.endswith("_test")
    assert schema_name.startswith("scene_pytest_")


def test_migrations_apply_to_a_clean_database(db_engine: Engine, alembic_config: Config) -> None:
    head = ScriptDirectory.from_config(alembic_config).get_current_head()

    with db_engine.connect() as connection:
        applied = connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()

    assert applied == head


def test_migrations_can_downgrade_and_upgrade(db_engine: Engine, alembic_config: Config) -> None:
    try:
        command.downgrade(alembic_config, "base")
        with db_engine.connect() as connection:
            assert connection.scalar(text("SELECT count(*) FROM alembic_version")) == 0
    finally:
        command.upgrade(alembic_config, "head")

    with db_engine.connect() as connection:
        assert connection.scalar(text("SELECT version_num FROM alembic_version")) == (
            ScriptDirectory.from_config(alembic_config).get_current_head()
        )


def test_session_changes_are_rolled_back_for_isolation(
    db_engine: Engine, db_session: Session
) -> None:
    db_session.execute(text("CREATE TABLE _pytest_isolation_probe (id integer)"))
    db_session.commit()

    with db_engine.connect() as other_connection:
        visible = other_connection.execute(
            text("SELECT to_regclass('_pytest_isolation_probe')")
        ).scalar_one()

    assert visible is None


def test_session_dependency_closes_after_success() -> None:
    session = FakeSession()
    dependency = get_db_session(request_for(session))

    assert next(dependency) is session
    with pytest.raises(StopIteration):
        next(dependency)

    assert session.closed is True
    assert session.rolled_back is False


def test_session_dependency_rolls_back_on_failure() -> None:
    session = FakeSession()
    dependency = get_db_session(request_for(session))

    next(dependency)
    with pytest.raises(RuntimeError, match="boom"):
        dependency.throw(RuntimeError("boom"))

    assert session.closed is True
    assert session.rolled_back is True
