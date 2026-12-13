from collections.abc import Iterator
from typing import Annotated, Any

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from scene_api import message_central
from scene_api.api.auth import require_admin
from scene_api.config import Settings
from scene_api.db.session import get_db_session
from scene_api.db.user import User
from scene_api.main import create_app

pytestmark = pytest.mark.usefixtures("clean_auth_limits")

DEMO = "/api/auth/demo"
CREDENTIALS = {"phone": "0000000000", "code": "000000"}


@pytest.fixture
def demo_client(
    db_session: Session, test_settings: Settings, db_engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    settings = test_settings.model_copy(
        update={
            "demo_auth_enabled": True,
            "test_database_url": db_engine.url.render_as_string(hide_password=False),
        }
    )
    application = create_app(settings)

    def session() -> Iterator[Session]:
        yield db_session

    def unexpected(*_args: str) -> None:
        pytest.fail("Demo authentication must never use the SMS provider")

    application.dependency_overrides[get_db_session] = session
    monkeypatch.setattr(message_central, "send_sms", unexpected)
    monkeypatch.setattr(message_central, "validate_sms", unexpected)

    @application.get("/admin-check")
    def admin_check(_admin: Annotated[User, Depends(require_admin)]) -> dict[str, bool]:
        return {"ok": True}

    with TestClient(application) as client:
        yield client


def demo_headers(client: TestClient) -> dict[str, str]:
    response = client.post(DEMO, json=CREDENTIALS)
    assert response.status_code == 200, response.text
    return {"Authorization": "Bearer " + response.json()["access_token"]}


def test_demo_creates_isolated_customers_without_sms(
    demo_client: TestClient, db_session: Session
) -> None:
    first = demo_headers(demo_client)
    second = demo_headers(demo_client)
    profiles = [
        demo_client.get("/api/auth/me", headers=headers).json() for headers in (first, second)
    ]
    assert profiles[0]["id"] != profiles[1]["id"]
    for profile in profiles:
        assert profile["role"] == "customer"
        assert profile["is_demo"] is True
        assert profile["email"] is None
    assert demo_client.get("/api/auth/me", headers=first).json() == profiles[0]
    for profile in profiles:
        row = db_session.execute(
            text("SELECT email, password_hash, verified_phone FROM users WHERE id = :id"),
            {"id": profile["id"]},
        ).one()
        assert tuple(row) == (None, None, None)
    assert db_session.scalar(text("SELECT count(*) FROM sms_challenges")) == 0
    assert (
        db_session.scalar(text("SELECT count(*) FROM users WHERE verified_phone IS NOT NULL")) == 0
    )


@pytest.mark.parametrize("changes", [{"code": "123456"}, {"phone": "9876543210"}])
def test_demo_rejects_other_credentials(demo_client: TestClient, changes: dict[str, str]) -> None:
    assert demo_client.post(DEMO, json=CREDENTIALS | changes).status_code == 401


def test_demo_cannot_access_admin_endpoint(demo_client: TestClient) -> None:
    assert demo_client.get("/admin-check", headers=demo_headers(demo_client)).status_code == 403


def test_demo_is_disabled_by_default(monkeypatch: pytest.MonkeyPatch, db_engine: Engine) -> None:
    monkeypatch.delenv("DEMO_AUTH_ENABLED", raising=False)
    sources: dict[str, Any] = {"_env_file": None}
    settings = Settings(
        app_env="test",
        test_database_url=db_engine.url.render_as_string(hide_password=False),
        **sources,
    )
    with TestClient(create_app(settings)) as client:
        assert client.get("/api/auth/demo/status").json() == {"enabled": False}
        assert client.post(DEMO, json=CREDENTIALS).status_code == 404
