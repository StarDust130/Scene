"""Serve a disposable PostgreSQL schema for the live booking browser tests."""

import uvicorn
from alembic import command
from postgres_schema import isolated_schema, migration_config
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from scene_api.api.auth import passwords
from scene_api.config import Settings
from scene_api.db.user import User
from scene_api.main import create_app


def main() -> None:
    settings = Settings(
        app_env="test",
        cors_origins=["http://localhost:5194"],
        demo_auth_enabled=False,
        message_central_customer_id="",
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
        finally:
            engine.dispose()
        isolated = settings.model_copy(
            update={
                "test_database_url": url.render_as_string(hide_password=False),
            }
        )
        uvicorn.run(create_app(isolated), host="127.0.0.1", port=8194, access_log=False)


if __name__ == "__main__":
    main()
