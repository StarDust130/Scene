from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text
from sqlalchemy.exc import IntegrityError

from scene_api.config import Settings
from scene_api.main import create_app

PATH = "/api/events"


def payload(**changes: object) -> dict[str, object]:
    return {
        "code": "SCENE-1",
        "name": "Midnight Jazz",
        "description": "A simulated show.",
        "venue": "Harbour Hall",
        "city": "Mumbai",
        "category": "concert",
        "starts_at": (datetime.now(UTC) + timedelta(days=2)).isoformat(),
        "ticket_price": "125.50",
        "capacity": 40,
        **changes,
    }


@pytest.fixture
def event_api(
    db_engine: Engine, test_settings: Settings
) -> Iterator[tuple[TestClient, dict[str, str], dict[str, str]]]:
    accounts = [(uuid4(), "admin"), (uuid4(), "customer")]
    with db_engine.begin() as conn:
        for user_id, role in accounts:
            conn.execute(
                text(
                    "INSERT INTO users (id, name, email, password_hash, role) "
                    "VALUES (:id, 'Fixture', :email, 'fixture', :role)"
                ),
                {"id": user_id, "email": f"{user_id}@example.com", "role": role},
            )
    settings = test_settings.model_copy(
        update={
            "test_database_url": db_engine.url.render_as_string(hide_password=False),
        }
    )
    app = create_app(settings)
    try:
        with TestClient(app) as client:
            now = datetime.now(UTC)
            headers = [
                {
                    "Authorization": "Bearer "
                    + jwt.encode(
                        {
                            "sub": str(user_id),
                            "iss": "scene",
                            "aud": "scene-api",
                            "iat": now,
                            "exp": now + timedelta(minutes=5),
                        },
                        app.state.jwt_key,
                        algorithm="HS256",
                    )
                }
                for user_id, _ in accounts
            ]
            yield client, headers[0], headers[1]
    finally:
        with db_engine.begin() as conn:
            if conn.scalar(text("SELECT to_regclass('events')")):
                conn.execute(text("DELETE FROM events"))
            for user_id, _ in accounts:
                conn.execute(text("DELETE FROM users WHERE id = :id"), {"id": user_id})


def test_create_authorization_and_duplicate(event_api, db_engine: Engine) -> None:
    client, admin, customer = event_api
    assert client.post(PATH, json=payload(), headers=customer).status_code == 403
    assert client.post(PATH, json=payload()).status_code == 401
    result = client.post(PATH, json=payload(), headers=admin)
    assert result.status_code == 201, result.text
    assert result.json()["available_seats"] == 40
    assert result.json()["ticket_price"] == "125.50"
    assert client.post(PATH, json=payload(code="scene-1"), headers=admin).status_code == 409
    with db_engine.connect() as conn:
        assert conn.scalar(text("SELECT count(*) FROM events")) == 1


@pytest.mark.parametrize(
    "change",
    [
        {"name": " "},
        {"starts_at": "2020-01-01T09:00:00"},
        {"starts_at": "2020-01-01T09:00:00Z"},
        {"ticket_price": "-0.01"},
        {"ticket_price": "2.001"},
        {"capacity": 0},
        {"capacity": 2.0},
        {"capacity": True},
    ],
)
def test_create_validates_input(event_api, change: dict[str, object]) -> None:
    client, admin, _ = event_api
    assert client.post(PATH, json=payload(**change), headers=admin).status_code == 422


def test_discovery_search_and_pagination(event_api, db_engine: Engine) -> None:
    client, admin, customer = event_api
    start = (datetime.now(UTC) + timedelta(days=2)).isoformat()
    for code, city, category, name, venue, price in [
        ("A", "Mumbai", "concert", "Midnight Jazz", "Harbour Hall", "125.50"),
        ("B", "Mumbai", "sports", "City Final", "Stadium", "300"),
        ("C", "Delhi", "theatre", "The Last Act", "Studio", "450"),
    ]:
        result = client.post(
            PATH,
            headers=admin,
            json=payload(
                code=code,
                city=city,
                category=category,
                name=name,
                venue=venue,
                ticket_price=price,
                starts_at=start,
            ),
        )
        assert result.status_code == 201, result.text
    with db_engine.begin() as conn:
        conn.execute(text("UPDATE events SET available_seats = 0 WHERE code = 'A'"))
        conn.execute(
            text("UPDATE events SET starts_at = now() - interval '1 day' WHERE code = 'C'")
        )
    assert client.get(PATH).status_code == 401
    assert client.get(PATH + "/search").status_code == 401
    page = client.get(PATH, headers=customer, params={"limit": 1}).json()
    assert page["total"] == 2
    assert page["items"][0]["code"] == "A"
    assert page["items"][0]["available_seats"] == 0
    assert (
        client.get(PATH, headers=customer, params={"limit": 1, "offset": 1}).json()["items"][0][
            "code"
        ]
        == "B"
    )
    for params in [
        {"name": "JAZZ"},
        {"city": "mUmBaI", "name": "jazz"},
        {"venue": "harbour"},
        {"category": "CoNcErT"},
        {"min_price": "125", "max_price": "125.50"},
        {"from_date": start, "to_date": start, "name": "jazz"},
        {
            "name": "jazz",
            "venue": "harbour",
            "category": "concert",
            "city": "mumbai",
            "min_price": "125",
            "max_price": "126",
            "from_date": start,
            "to_date": start,
        },
    ]:
        result = client.get(PATH + "/search", headers=customer, params=params)
        assert result.status_code == 200, result.text
        assert [event["code"] for event in result.json()["items"]] == ["A"]
    assert (
        client.get(PATH + "/search", headers=customer, params={"city": "delhi"}).json()["total"]
        == 0
    )
    with db_engine.begin() as conn:
        conn.execute(
            text("UPDATE events SET starts_at = starts_at + interval '1 day' WHERE code = 'B'")
        )
    for boundary, expected in [
        ({"to_date": start}, "A"),
        ({"from_date": (datetime.fromisoformat(start) + timedelta(hours=1)).isoformat()}, "B"),
        ({"max_price": "200"}, "A"),
        ({"min_price": "200"}, "B"),
    ]:
        result = client.get(PATH + "/search", headers=customer, params=boundary)
        assert [event["code"] for event in result.json()["items"]] == [expected]
    for params in [
        {"min_price": 300, "max_price": 100},
        {"limit": 0},
        {"from_date": "2028-01-01T00:00:00Z", "to_date": start},
    ]:
        assert client.get(PATH + "/search", headers=customer, params=params).status_code == 422


def test_update_archive_and_inventory(event_api, db_engine: Engine) -> None:
    client, admin, customer = event_api
    created = client.post(PATH, json=payload(), headers=admin)
    assert created.status_code == 201, created.text
    path = PATH + "/" + created.json()["id"]
    assert client.post(PATH, json=payload(code="SECOND"), headers=admin).status_code == 201
    assert client.put(path, json={"code": "SECOND"}, headers=admin).status_code == 409
    assert client.put(path, json={"name": "Evening Jazz"}, headers=customer).status_code == 403
    assert (
        client.put(path, json={"name": "Evening Jazz"}, headers=admin).json()["name"]
        == "Evening Jazz"
    )
    assert client.put(path, json={"capacity": 10}, headers=admin).status_code == 422
    for invalid in (0, -1, 1.5, 2.0, "5", True):
        assert (
            client.post(path + "/add-seats", json={"seats": invalid}, headers=admin).status_code
            == 422
        )
    with ThreadPoolExecutor(max_workers=4) as pool:
        responses = list(
            pool.map(
                lambda _: client.post(path + "/add-seats", json={"seats": 2}, headers=admin),
                range(4),
            )
        )
    assert all(response.status_code == 200 for response in responses)
    event = client.get(path, headers=customer).json()
    assert event["capacity"] == event["available_seats"] == 48
    with pytest.raises(IntegrityError):
        with db_engine.begin() as conn:
            conn.execute(text("UPDATE events SET available_seats = -1 WHERE code = 'SCENE-1'"))
    assert client.get(path, headers=customer).json()["available_seats"] == 48
    assert client.delete(path, headers=customer).status_code == 403
    assert client.delete(path, headers=admin).status_code == 204
    assert client.get(path, headers=customer).status_code == 404
    assert client.delete(path, headers=admin).status_code == 404
    assert client.put(path, json={"name": "Archived"}, headers=admin).status_code == 404
    with db_engine.connect() as conn:
        assert conn.scalar(
            text("SELECT archived_at IS NOT NULL FROM events WHERE code = 'SCENE-1'")
        )


def test_concurrent_duplicate_creation(event_api) -> None:
    client, admin, _ = event_api
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(
            pool.map(lambda _: client.post(PATH, json=payload(), headers=admin), range(2))
        )
    assert sorted(response.status_code for response in responses) == [201, 409]


def test_seed_is_idempotent_and_includes_all_cities(db_session) -> None:
    from scene_api.seed_events import seed

    assert seed(db_session) == 6
    assert seed(db_session) == 0
    rows = db_session.execute(
        text("SELECT city, is_simulated, starts_at > now() FROM events")
    ).all()
    assert {row.city for row in rows} == {
        "Bengaluru",
        "Mumbai",
        "Delhi",
        "Hyderabad",
        "Pune",
        "Chennai",
    }
    assert all(row[1] and row[2] for row in rows)


def test_event_start_requires_an_explicit_timezone_string(event_api) -> None:
    client, admin, _ = event_api
    epoch = (datetime.now(UTC) + timedelta(days=2)).timestamp()
    for value in [epoch, str(epoch)]:
        assert client.post(PATH, json=payload(starts_at=value), headers=admin).status_code == 422
    local_start = datetime.now(UTC) + timedelta(days=2)
    assert (
        client.post(PATH, json=payload(starts_at=local_start.isoformat()), headers=admin)
        .json()["starts_at"]
        .endswith("Z")
    )


def test_seed_renews_catalogue_without_touching_previous_occurrences(db_session) -> None:
    from scene_api.seed_events import seed

    day = datetime(2026, 12, 28, 18, 31, tzinfo=UTC)
    assert seed(db_session, now=day) == 6
    db_session.execute(text("UPDATE events SET available_seats = 0, archived_at = now()"))
    db_session.commit()
    assert seed(db_session, now=day) == 0
    assert seed(db_session, now=day + timedelta(days=7)) == 6
    assert (
        db_session.scalar(
            text(
                "SELECT count(*) FROM events WHERE available_seats = 0 AND archived_at IS NOT NULL"
            )
        )
        == 6
    )


def test_concurrent_seed_inserts_each_occurrence_once(db_engine: Engine) -> None:
    from threading import Barrier

    from sqlalchemy.orm import Session

    from scene_api.seed_events import seed

    time = datetime(2090, 12, 31, 18, 31, tzinfo=UTC)
    start = Barrier(2, timeout=5)

    def run() -> int:
        with Session(db_engine) as session:
            start.wait()
            return seed(session, now=time)

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            first, second = pool.submit(run), pool.submit(run)
            assert sorted([first.result(timeout=10), second.result(timeout=10)]) == [0, 6]
        with db_engine.connect() as conn:
            assert (
                conn.scalar(
                    text("SELECT count(*) FROM events WHERE starts_at >= :time"), {"time": time}
                )
                == 6
            )
            assert (
                conn.scalar(
                    text(
                        "SELECT count(*) FROM events WHERE starts_at >= :time "
                        "AND EXTRACT(hour FROM starts_at AT TIME ZONE 'Asia/Kolkata') = 19"
                    ),
                    {"time": time},
                )
                == 6
            )
    finally:
        with db_engine.begin() as conn:
            conn.execute(text("DELETE FROM events WHERE starts_at >= :time"), {"time": time})
