from collections.abc import Callable

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from scene_api.config import Settings
from scene_api.main import create_app


def test_not_found_errors_have_a_consistent_shape(client: TestClient) -> None:
    response = client.get("/api/does-not-exist")

    body = response.json()
    assert response.status_code == 404
    assert body["error"]["code"] == "not_found"
    assert body["error"]["message"]
    assert body["request_id"] == response.headers["x-request-id"]


def test_validation_errors_have_a_consistent_shape(
    app_factory: Callable[[], FastAPI],
) -> None:
    application = app_factory()

    @application.get("/_test/validation")
    def validation_endpoint(quantity: int) -> dict[str, int]:
        return {"quantity": quantity}

    with TestClient(application, raise_server_exceptions=False) as client:
        response = client.get("/_test/validation", params={"quantity": "two"})

    body = response.json()
    assert response.status_code == 422
    assert body["error"]["code"] == "validation_error"
    assert body["error"]["details"][0]["location"] == ["query", "quantity"]
    assert body["request_id"] == response.headers["x-request-id"]


def test_unexpected_errors_do_not_leak_internal_details(
    test_settings: Settings,
    capsys: pytest.CaptureFixture[str],
) -> None:
    origin = "http://localhost:5173"
    application = create_app(test_settings.model_copy(update={"cors_origins": [origin]}))

    @application.get("/_test/failure")
    def failure_endpoint() -> None:
        raise RuntimeError("internal detail that must not leak")

    with TestClient(application) as client:
        response = client.get("/_test/failure", headers={"Origin": origin})

    body = response.json()
    assert response.status_code == 500
    assert body["error"] == {
        "code": "internal_server_error",
        "message": "An unexpected error occurred.",
    }
    assert body["request_id"] == response.headers["x-request-id"]
    assert "internal detail" not in response.text
    assert response.headers["access-control-allow-origin"] == origin
    assert response.headers["access-control-expose-headers"] == "X-Request-ID, Retry-After"
    stdout = capsys.readouterr().out
    assert "request_failed" in stdout
    assert "internal detail that must not leak" not in stdout
