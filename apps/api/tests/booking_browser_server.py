"""Serve a disposable PostgreSQL schema for the live booking browser tests."""

from unittest.mock import patch

import uvicorn
from alembic import command
from postgres_schema import isolated_schema, migration_config
from pydantic import SecretStr
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from scene_api.api.auth import passwords
from scene_api.config import Settings
from scene_api.db.user import User
from scene_api.main import create_app
from scene_api.seed_events import seed


def verify_test_code(token: str, verification_id: str, mobile: str, code: str) -> bool:
    return token == "offline-fixture" and verification_id == "offline" and code == "123456"


def main() -> None:
    settings = Settings(
        app_env="test",
        cors_origins=["http://localhost:5194"],
        demo_auth_enabled=True,
        omdb_api_key=SecretStr("offline-fixture"),
        message_central_customer_id="fixture",
        message_central_auth_token=SecretStr("offline-fixture"),
    )
    with isolated_schema(settings.effective_database_url) as url:
        command.upgrade(migration_config(url), "head")
        engine = create_engine(url)
        try:
            with Session(engine) as session:
                session.add(
                    User(
                        name="Browser fixture administrator",
                        email="booking-admin@example.com",
                        role="admin",
                        password_hash=passwords.hash("booking-browser-fixture"),
                    )
                )
                session.commit()
                seed(session)
        finally:
            engine.dispose()
        isolated = settings.model_copy(
            update={
                "test_database_url": url.render_as_string(hide_password=False),
            }
        )
        with (
            patch(
                "scene_api.providers.lookup",
                return_value={
                    "title": "Interstellar",
                    "runtime": 169,
                    "director": "Christopher Nolan",
                    "genre": "Sci-Fi",
                    "language": "English",
                    "year": "2014",
                    "id": "tt0816692",
                },
            ),
            patch("scene_api.message_central.send_sms", return_value=("offline", 180)),
            patch("scene_api.message_central.validate_sms", side_effect=verify_test_code),
        ):
            uvicorn.run(create_app(isolated), host="127.0.0.1", port=8194, access_log=False)


if __name__ == "__main__":
    main()
