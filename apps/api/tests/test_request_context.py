import re

from fastapi.testclient import TestClient

REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,128}$")


def test_requests_receive_a_generated_request_id(client: TestClient) -> None:
    response = client.get("/api/health")

    request_id = response.headers["x-request-id"]
    assert REQUEST_ID_PATTERN.fullmatch(request_id)
    assert len(request_id) == 32


def test_safe_incoming_request_id_is_preserved(client: TestClient) -> None:
    response = client.get("/api/health", headers={"X-Request-ID": "client.request-123"})

    assert response.headers["x-request-id"] == "client.request-123"


def test_unsafe_incoming_request_id_is_replaced(client: TestClient) -> None:
    response = client.get("/api/health", headers={"X-Request-ID": "unsafe id with spaces"})

    request_id = response.headers["x-request-id"]
    assert request_id != "unsafe id with spaces"
    assert REQUEST_ID_PATTERN.fullmatch(request_id)
