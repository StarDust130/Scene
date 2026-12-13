from collections.abc import Callable, Iterator
from uuid import UUID

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from scene_api.db.session import get_db_session


def test_register_persists_a_customer_in_postgresql(
    app_factory: Callable[[], FastAPI], db_session: Session
) -> None:
    application = app_factory()

    def isolated_session() -> Iterator[Session]:
        yield db_session

    application.dependency_overrides[get_db_session] = isolated_session
    with TestClient(application) as client:
        response = client.post(
            "/api/auth/register",
            json={
                "name": "Scene Customer",
                "email": "customer@example.com",
                "password": "a-long-demo-passphrase",
            },
        )

    assert response.status_code == 201, response.text
    user_id = UUID(response.json()["id"])
    db_session.expire_all()
    user = db_session.execute(
        text("SELECT name, email, role FROM users WHERE id = :id"), {"id": user_id}
    ).one()
    assert tuple(user) == ("Scene Customer", "customer@example.com", "customer")
