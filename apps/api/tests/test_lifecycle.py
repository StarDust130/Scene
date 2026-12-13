from fastapi.testclient import TestClient
from sqlalchemy import Engine, event, text

from scene_api.config import Settings
from scene_api.main import create_app


def test_app_lifespan_creates_and_disposes_the_database_engine(
    test_settings: Settings,
) -> None:
    application = create_app(test_settings)
    closed_connections: list[bool] = []

    with TestClient(application) as client:
        assert client.get("/api/health").status_code == 200
        engine = application.state.engine
        assert isinstance(engine, Engine)
        event.listen(engine.pool, "close", lambda *_: closed_connections.append(True))
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

    assert closed_connections
