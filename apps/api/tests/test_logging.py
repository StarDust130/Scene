import io
import json
from collections.abc import Iterator

import pytest
import structlog

from scene_api.logging import configure_logging, get_logger


@pytest.fixture(autouse=True)
def reset_structlog() -> Iterator[None]:
    structlog.contextvars.clear_contextvars()
    yield
    structlog.reset_defaults()
    structlog.contextvars.clear_contextvars()


def test_json_logs_include_context_and_structured_fields() -> None:
    stream = io.StringIO()
    configure_logging("INFO", json_logs=True, stream=stream)

    with structlog.contextvars.bound_contextvars(request_id="request-123"):
        get_logger().info("ticket_requested", ticket_count=2)

    payload = json.loads(stream.getvalue())

    assert payload["event"] == "ticket_requested"
    assert payload["level"] == "info"
    assert payload["request_id"] == "request-123"
    assert payload["ticket_count"] == 2
    assert "timestamp" in payload
