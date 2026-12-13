from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.schema import CreateSchema, DropSchema

API_ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def isolated_schema(test_database_url: str) -> Iterator[URL]:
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


def migration_config(url: URL) -> Config:
    config = Config(str(API_ROOT / "alembic.ini"))
    config.attributes["database_url"] = url
    return config
