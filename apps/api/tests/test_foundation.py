from collections.abc import Callable

from fastapi import FastAPI
from fastapi.testclient import TestClient

from scene_api.main import create_app


def test_openapi_is_available() -> None:
    with TestClient(create_app()) as client:
        response = client.get("/openapi.json")
    assert response.status_code == 200
    assert response.json()["info"]["title"] == "Scene API"


def test_large_json_responses_are_compressed(app_factory: Callable[[], FastAPI]) -> None:
    application = app_factory()

    @application.get("/large")
    def large() -> dict[str, str]:
        return {"payload": "x" * 4096}

    with TestClient(application) as client:
        response = client.get("/large", headers={"Accept-Encoding": "gzip"})

    assert response.status_code == 200
    assert response.headers.get("content-encoding") == "gzip"
