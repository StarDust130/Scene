from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from scene_api.config import Settings
from scene_api.db.session import get_db_session
from scene_api.main import create_app

pytestmark = pytest.mark.usefixtures("clean_auth_limits")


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


def test_password_login_recovers_the_registered_identity(
    app_factory: Callable[[], FastAPI], db_session: Session
) -> None:
    application = app_factory()

    def isolated_session() -> Iterator[Session]:
        yield db_session

    application.dependency_overrides[get_db_session] = isolated_session
    credentials = {"email": "login@example.com", "password": "a-long-demo-passphrase"}
    with TestClient(application) as client:
        created = client.post("/api/auth/register", json={"name": "Login", **credentials})
        assert created.status_code == 201
        login = client.post("/api/auth/login", json=credentials)
        assert login.status_code == 200, login.text
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        assert client.get("/api/auth/me", headers=headers).json() == created.json()
        assert client.get("/api/auth/me").status_code == 401
        assert (
            client.post("/api/auth/login", json={**credentials, "password": "wrong"}).status_code
            == 401
        )


def test_password_login_limits_repeated_attempts(
    app_factory: Callable[[], FastAPI], db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("scene_api.auth_limits.current_second", lambda _: 120)
    application = app_factory()

    def isolated_session() -> Iterator[Session]:
        yield db_session

    application.dependency_overrides[get_db_session] = isolated_session
    credentials = {"email": "missing@example.com", "password": "wrong"}
    with TestClient(application) as client:
        for _ in range(10):
            assert client.post("/api/auth/login", json=credentials).status_code == 401
        response = client.post("/api/auth/login", json=credentials)
    assert response.status_code == 429, response.text


@pytest.fixture
def auth_client(app_factory: Callable[[], FastAPI], db_session: Session) -> Iterator[TestClient]:
    application = app_factory()

    def isolated_session() -> Iterator[Session]:
        yield db_session

    application.dependency_overrides[get_db_session] = isolated_session
    with TestClient(application) as client:
        yield client


def test_registration_normalizes_email_and_hashes_password(
    auth_client: TestClient, db_session: Session
) -> None:
    credentials = {
        "name": "Customer",
        "email": "MiXeD@example.com",
        "password": "demo-passphrase-1",
    }
    response = auth_client.post("/api/auth/register", json=credentials)
    assert response.status_code == 201
    assert set(response.json()) == {"name", "email", "id", "role"}
    assert response.json()["email"] == "mixed@example.com"
    password_hash = db_session.scalar(text("SELECT password_hash FROM users"))
    assert isinstance(password_hash, str) and password_hash.startswith("$argon2id$")
    assert credentials["password"] not in password_hash
    duplicate = auth_client.post("/api/auth/register", json=credentials)
    assert duplicate.status_code == 409
    assert db_session.scalar(text("SELECT count(*) FROM users")) == 1


@pytest.mark.parametrize(
    "invalid",
    [{"role": "admin"}, {"email": "invalid"}, {"name": " "}, {"password": "short"}],
)
def test_registration_rejects_invalid_input(
    auth_client: TestClient, invalid: dict[str, str]
) -> None:
    data = {"name": "Customer", "email": "customer@example.com", "password": "demo-passphrase-1"}
    response = auth_client.post("/api/auth/register", json=data | invalid)
    assert response.status_code == 422
    assert data["password"] not in response.text


def test_me_rejects_malformed_tokens(auth_client: TestClient) -> None:
    assert (
        auth_client.get("/api/auth/me", headers={"Authorization": "Bearer invalid"}).status_code
        == 401
    )


def test_admin_dependency_checks_current_database_role(
    app_factory: Callable[[], FastAPI], db_session: Session
) -> None:
    from typing import Annotated

    from fastapi import Depends

    from scene_api.api.auth import require_admin
    from scene_api.db.user import User

    application = app_factory()

    def isolated_session() -> Iterator[Session]:
        yield db_session

    @application.get("/admin-check")
    def admin_check(admin: Annotated[User, Depends(require_admin)]) -> dict[str, str]:
        return {"role": admin.role}

    application.dependency_overrides[get_db_session] = isolated_session
    credentials = {"email": "role@example.com", "password": "demo-passphrase-1"}
    with TestClient(application) as client:
        assert (
            client.post("/api/auth/register", json={"name": "Role", **credentials}).status_code
            == 201
        )
        login = client.post("/api/auth/login", json=credentials)
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        assert client.get("/admin-check", headers=headers).status_code == 403
        db_session.execute(text("UPDATE users SET role = 'admin' WHERE email = 'role@example.com'"))
        db_session.commit()
        db_session.expire_all()
        assert client.get("/admin-check", headers=headers).json() == {"role": "admin"}


def test_admin_shortcut_issues_a_token_for_an_existing_admin(
    auth_client: TestClient, db_session: Session
) -> None:
    from scene_api.api.auth import passwords
    from scene_api.db.user import User

    db_session.add(
        User(
            name="Demo administrator",
            email="shortcut-admin@example.com",
            password_hash=passwords.hash("demo-passphrase-1"),
            role="admin",
        )
    )
    db_session.commit()
    db_session.expire_all()
    response = auth_client.post("/api/auth/admin-access", json={})
    assert response.status_code == 200
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    assert auth_client.get("/api/auth/me", headers=headers).json()["role"] == "admin"


def test_me_rejects_expired_and_wrongly_signed_tokens(
    app_factory: Callable[[], FastAPI], db_session: Session
) -> None:
    from datetime import UTC, datetime, timedelta
    from secrets import token_urlsafe

    import jwt

    application = app_factory()

    def isolated_session() -> Iterator[Session]:
        yield db_session

    application.dependency_overrides[get_db_session] = isolated_session
    with TestClient(application) as client:
        response = client.post(
            "/api/auth/register",
            json={
                "name": "JWT",
                "email": "jwt@example.com",
                "password": "demo-passphrase-1",
            },
        )
        now = datetime.now(UTC)
        claims = {
            "sub": response.json()["id"],
            "iat": now - timedelta(hours=1),
            "iss": "scene",
            "aud": "scene-api",
        }
        for expiry, key in [
            (now - timedelta(minutes=1), application.state.jwt_key),
            (now + timedelta(minutes=1), token_urlsafe(48)),
        ]:
            token = jwt.encode({**claims, "exp": expiry}, key, algorithm="HS256")
            assert (
                client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code
                == 401
            )


def test_concurrent_registration_has_one_winner(db_engine: Engine, test_settings: Settings) -> None:
    url = db_engine.url.render_as_string(hide_password=False)
    application = create_app(test_settings.model_copy(update={"test_database_url": url}))
    barrier = Barrier(2)
    email = "race@example.com"
    with TestClient(application) as client:

        def register(email_address: str) -> int:
            barrier.wait(timeout=5)
            return client.post(
                "/api/auth/register",
                json={
                    "name": "Concurrent",
                    "email": email_address,
                    "password": "demo-passphrase-1",
                },
            ).status_code

        try:
            with ThreadPoolExecutor(max_workers=2) as workers:
                statuses = list(workers.map(register, [email, email.upper()]))
            assert sorted(statuses) == [201, 409]
            with db_engine.connect() as connection:
                assert (
                    connection.scalar(
                        text("SELECT count(*) FROM users WHERE email = :email"), {"email": email}
                    )
                    == 1
                )
        finally:
            with db_engine.begin() as connection:
                connection.execute(text("DELETE FROM users WHERE email = :email"), {"email": email})


def test_provisioning_creates_an_admin_without_replacing_existing_user(
    test_settings: Settings, db_engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    from scene_api import provision_admin

    settings = test_settings.model_copy(
        update={"test_database_url": db_engine.url.render_as_string(hide_password=False)}
    )
    email = "provisioned@example.com"
    monkeypatch.setattr("sys.argv", ["provision_admin", email, "--name", "Scene Admin"])
    monkeypatch.setattr(provision_admin, "get_settings", lambda: settings)
    monkeypatch.setattr(provision_admin, "getpass", lambda _: "demo-passphrase-1")
    try:
        provision_admin.main()
        with pytest.raises(SystemExit, match="1"):
            provision_admin.main()
        with db_engine.connect() as connection:
            roles = (
                connection.execute(
                    text("SELECT role FROM users WHERE email = :email"), {"email": email}
                )
                .scalars()
                .all()
            )
            assert roles == ["admin"]
    finally:
        with db_engine.begin() as connection:
            connection.execute(text("DELETE FROM users WHERE email = :email"), {"email": email})


def test_provisioning_reads_password_from_stdin(
    test_settings: Settings, db_engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    from io import StringIO

    from scene_api import provision_admin

    settings = test_settings.model_copy(
        update={"test_database_url": db_engine.url.render_as_string(hide_password=False)}
    )
    email = "provisioned-stdin@example.com"
    monkeypatch.setattr(
        "sys.argv",
        ["provision_admin", email, "--name", "Scene Admin", "--password-stdin"],
    )
    monkeypatch.setattr("sys.stdin", StringIO("demo-passphrase-1\n"))
    monkeypatch.setattr(provision_admin, "get_settings", lambda: settings)
    try:
        provision_admin.main()
        with db_engine.connect() as connection:
            role = connection.scalar(
                text("SELECT role FROM users WHERE email = :email"), {"email": email}
            )
            assert role == "admin"
    finally:
        with db_engine.begin() as connection:
            connection.execute(text("DELETE FROM users WHERE email = :email"), {"email": email})


def test_independent_api_instances_share_failed_login_budget(
    db_engine: Engine, test_settings
) -> None:
    settings = test_settings.model_copy(
        update={
            "test_database_url": db_engine.url.render_as_string(hide_password=False),
        }
    )
    credentials = {"email": "shared-limit@example.com", "password": "wrong"}
    with TestClient(create_app(settings), client=("shared-limit", 50000)) as first:
        with TestClient(create_app(settings), client=("shared-limit", 50001)) as second:
            for _ in range(5):
                assert first.post("/api/auth/login", json=credentials).status_code == 401
                assert second.post("/api/auth/login", json=credentials).status_code == 401
            rejected = second.post(
                "/api/auth/login",
                json=credentials,
                headers={"X-Forwarded-For": "198.51.100.1"},
            )
    assert rejected.status_code == 429
    assert int(rejected.headers["Retry-After"]) > 0


def test_concurrent_shared_auth_throttle_and_cleanup(
    db_engine: Engine, test_settings: Settings
) -> None:
    from scene_api.auth_limits import cleanup

    settings = test_settings.model_copy(
        update={
            "test_database_url": db_engine.url.render_as_string(hide_password=False),
        }
    )
    credentials = {"email": "global-race@example.com", "password": "bad"}
    with TestClient(create_app(settings)) as one, TestClient(create_app(settings)) as two:
        barrier = Barrier(12, timeout=5)

        def attempt(i: int) -> int:
            barrier.wait()
            client = one if i % 2 else two
            return client.post("/api/auth/login", json=credentials).status_code

        with ThreadPoolExecutor(max_workers=12) as pool:
            statuses = list(pool.map(attempt, range(12)))
    assert sorted(statuses) == [401] * 10 + [429] * 2
    with db_engine.begin() as connection:
        connection.execute(text('UPDATE auth_limits SET "window" = 0'))
    with Session(db_engine) as session:
        assert cleanup(session) >= 2
        assert cleanup(session) == 0
