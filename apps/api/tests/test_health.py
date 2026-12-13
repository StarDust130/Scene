from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import make_url

from scene_api.config import Settings
from scene_api.main import create_app


def test_health_returns_ok(client: TestClient) -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_checks_a_real_postgresql_connection(client: TestClient) -> None:
    response = client.get("/api/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "ok"}


def test_readiness_returns_service_unavailable_when_database_is_down(
    test_settings: Settings,
    capsys: pytest.CaptureFixture[str],
) -> None:
    missing_database = f"scene_unavailable_{uuid4().hex}_test"
    url = make_url(test_settings.effective_database_url).set(database=missing_database)
    settings = Settings(
        app_env="test",
        test_database_url=url.render_as_string(hide_password=False),
    )

    with TestClient(create_app(settings)) as client:
        assert client.get("/api/health").status_code == 200
        response = client.get("/api/health/ready")

    body = response.json()
    assert response.status_code == 503
    assert body["error"]["code"] == "service_unavailable"
    assert body["error"]["message"] == "Database is not ready."
    assert body["request_id"] == response.headers["x-request-id"]
    stdout = capsys.readouterr().out
    assert "database_not_ready" in stdout
    assert missing_database not in stdout
