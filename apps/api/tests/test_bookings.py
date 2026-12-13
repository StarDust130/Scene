from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from scene_api.config import Settings
from scene_api.db.event import Event
from scene_api.db.user import User
from scene_api.main import create_app


@dataclass
class BookingApi:
    client: TestClient
    engine: Engine
    event: UUID
    user: UUID
    headers: list[dict[str, str]]

    @property
    def path(self) -> str:
        return f"/api/events/{self.event}"

    def book(self, tickets: int = 1, account: int = 0):
        return self.client.post(
            self.path + "/book", json={"tickets": tickets}, headers=self.headers[account]
        )

    def cancel(self, booking: str, account: int = 0):
        return self.client.post(f"/api/bookings/{booking}/cancel", headers=self.headers[account])

    def history(self, account: int = 0):
        return self.client.get("/api/bookings/me", headers=self.headers[account])

    def inventory(self) -> tuple[int, int]:
        with self.engine.connect() as conn:
            row = conn.execute(
                text("SELECT capacity, available_seats FROM events WHERE id = :id"),
                {"id": self.event},
            ).one()
        return row.capacity, row.available_seats

    def change(self, clause: str) -> None:
        with self.engine.begin() as conn:
            conn.execute(text(f"UPDATE events SET {clause} WHERE id = :id"), {"id": self.event})

    def rows(self):
        with self.engine.connect() as conn:
            return conn.execute(
                text("SELECT * FROM bookings WHERE event_id = :id ORDER BY booked_at, id"),
                {"id": self.event},
            ).all()


@pytest.fixture
def booking_api(db_engine: Engine, test_settings: Settings) -> Iterator[BookingApi]:
    now = datetime.now(UTC)
    users = [uuid4() for _ in range(3)]
    event = uuid4()
    with Session(db_engine) as session:
        session.add_all(
            User(
                id=user,
                name="Booking fixture",
                email=f"{user}@example.com",
                password_hash="fixture",
                role="admin" if i == 2 else "customer",
            )
            for i, user in enumerate(users)
        )
        session.add(
            Event(
                id=event,
                code="BOOK-" + event.hex[:12].upper(),
                name="Booking fixture",
                description="Simulated show",
                venue="Test Hall",
                city="Pune",
                category="concert",
                starts_at=now + timedelta(days=2),
                ticket_price=Decimal("125.50"),
                capacity=12,
                available_seats=10,
            )
        )
        session.commit()
    url = db_engine.url
    options = str(url.query.get("options", "")) + " -c lock_timeout=6000 -c statement_timeout=9000"
    settings = test_settings.model_copy(
        update={
            "test_database_url": url.update_query_dict(
                {
                    "options": options,
                    "application_name": f"scene-book-{event.hex}",
                }
            ).render_as_string(hide_password=False),
        }
    )
    app = create_app(settings)
    try:
        with TestClient(app, raise_server_exceptions=False) as client:
            headers = [
                {
                    "Authorization": "Bearer "
                    + jwt.encode(
                        {
                            "sub": str(user),
                            "iss": "scene",
                            "aud": "scene-api",
                            "iat": now,
                            "exp": now + timedelta(minutes=10),
                        },
                        app.state.jwt_key,
                        algorithm="HS256",
                    )
                }
                for user in users
            ]
            yield BookingApi(client, db_engine, event, users[0], headers)
    finally:
        with db_engine.begin() as conn:
            if conn.scalar(text("SELECT to_regclass('bookings')")):
                conn.execute(text("DELETE FROM bookings WHERE event_id = :id"), {"id": event})
            conn.execute(text("DELETE FROM events WHERE id = :id"), {"id": event})
            for user in users:
                conn.execute(text("DELETE FROM users WHERE id = :id"), {"id": user})


def create(api: BookingApi, tickets: int = 1) -> dict:
    response = api.book(tickets)
    assert response.status_code == 201, response.text
    return response.json()


def test_booking_persists_exact_price_quantity_and_inventory(booking_api: BookingApi) -> None:
    api = booking_api
    booking = create(api, 3)
    assert api.inventory() == (12, 7)
    assert booking["event_id"] == str(api.event)
    assert booking["tickets"] == 3
    assert booking["unit_price"] == "125.50"
    assert booking["total_price"] == "376.50"
    assert booking["status"] == "confirmed"
    (row,) = api.rows()
    assert row.user_id == api.user and row.event_id == api.event
    assert row.tickets == 3 and row.unit_price == Decimal("125.50")
    assert row.total_price == Decimal("376.50")
    assert row.booked_at == datetime.fromisoformat(booking["booked_at"])


@pytest.mark.parametrize(
    "payload",
    [
        {"tickets": 0},
        {"tickets": -1},
        {"tickets": 2.5},
        {"tickets": 2.0},
        {"tickets": True},
        {"tickets": "2"},
        {"tickets": None},
        {},
        {"tickets": 1_000_001},
        {"tickets": 2, "unit_price": "0.01"},
        {"tickets": 2, "total_price": "0.02"},
        {"tickets": 2, "user_id": "other"},
    ],
)
def test_invalid_booking_bodies_leave_inventory_unchanged(
    booking_api: BookingApi, payload: dict[str, object]
) -> None:
    api = booking_api
    assert (
        api.client.post(api.path + "/book", headers=api.headers[0], json=payload).status_code == 422
    )
    assert api.inventory() == (12, 10)
    assert not api.rows()


@pytest.mark.parametrize(
    ("change", "quantity", "status", "available"),
    [
        ("available_seats = 0", 1, 409, 0),
        ("available_seats = 10", 11, 409, 10),
        ("starts_at = clock_timestamp() - interval '1 day'", 1, 409, 10),
        ("archived_at = clock_timestamp()", 1, 404, 10),
    ],
)
def test_booking_rejects_unavailable_events(
    booking_api: BookingApi, change: str, quantity: int, status: int, available: int
) -> None:
    booking_api.change(change)
    assert booking_api.book(quantity).status_code == status
    assert booking_api.inventory() == (12, available)
    assert not booking_api.rows()


def test_missing_event_and_unauthenticated_booking(booking_api: BookingApi) -> None:
    api = booking_api
    assert api.client.post(api.path + "/book", json={"tickets": 1}).status_code == 401
    assert (
        api.client.post(
            f"/api/events/{uuid4()}/book", json={"tickets": 1}, headers=api.headers[0]
        ).status_code
        == 404
    )
    assert api.inventory() == (12, 10) and not api.rows()


def test_owner_cancel_and_history_retains_snapshots(booking_api: BookingApi) -> None:
    api = booking_api
    first = create(api, 3)
    assert (
        api.client.put(api.path, json={"ticket_price": "49.10"}, headers=api.headers[2]).status_code
        == 200
    )
    second = create(api, 2)
    assert second["total_price"] == "98.20"
    assert api.history(1).json()["items"] == []
    assert api.client.get("/api/bookings/me").status_code == 401

    for other in (1, 2):
        assert api.cancel(first["id"], other).status_code == 404
    url = f"/api/bookings/{first['id']}/cancel"
    assert api.client.post(url).status_code == 401
    assert api.cancel(str(uuid4())).status_code == 404
    cancelled = api.cancel(first["id"])
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["status"] == "cancelled"
    assert cancelled.json()["cancelled_at"]
    assert api.cancel(first["id"]).status_code == 409
    assert api.inventory() == (12, 8)
    page = api.history().json()
    assert page["total"] == 2
    assert [item["id"] for item in page["items"]] == [second["id"], first["id"]]
    historical = page["items"][1]
    for key in ("tickets", "unit_price", "total_price", "booked_at"):
        assert historical[key] == first[key]
    assert historical["cancelled_at"] == cancelled.json()["cancelled_at"]
    rows = {str(row.id): row for row in api.rows()}
    assert rows[first["id"]].cancelled_at == datetime.fromisoformat(historical["cancelled_at"])
    assert rows[first["id"]].total_price == Decimal("376.50")
    assert api.client.get(
        "/api/bookings/me", params={"limit": 1, "offset": 1}, headers=api.headers[0]
    ).json()["items"] == [historical]


def test_admin_mutations_and_archived_past_history(booking_api: BookingApi) -> None:
    api = booking_api
    booking = create(api, 3)
    assert api.client.delete(api.path, headers=api.headers[2]).status_code == 409
    assert (
        api.client.put(
            api.path,
            json={
                "starts_at": (datetime.now(UTC) + timedelta(days=5)).isoformat(),
            },
            headers=api.headers[2],
        ).status_code
        == 409
    )
    for field in ("capacity", "available_seats"):
        assert api.client.put(api.path, json={field: 1}, headers=api.headers[2]).status_code == 422
    assert api.inventory() == (12, 7)
    api.change("starts_at = clock_timestamp() - interval '1 minute'")
    assert api.cancel(booking["id"]).status_code == 409
    assert api.client.delete(api.path, headers=api.headers[2]).status_code == 204
    assert api.book().status_code == 404
    (history,) = api.history().json()["items"]
    assert history["id"] == booking["id"] and history["status"] == "confirmed"
    assert history["event"]["archived_at"]
    assert not history["can_cancel"]
    assert api.inventory() == (12, 7)


def test_booking_database_constraints_and_reference_protection(booking_api: BookingApi) -> None:
    api = booking_api
    booking = create(api, 3)
    for clause in (
        "tickets = 0",
        "unit_price = -1",
        "total_price = -1",
        "total_price = 1",
        "status = 'cancelled'",
        "status = 'invalid'",
        "cancelled_at = booked_at",
        "user_id = gen_random_uuid()",
        "event_id = gen_random_uuid()",
    ):
        with pytest.raises(IntegrityError), api.engine.begin() as conn:
            conn.execute(
                text(f"UPDATE bookings SET {clause} WHERE id = :id"), {"id": booking["id"]}
            )
    for table, identifier in (("events", api.event), ("users", api.user)):
        with pytest.raises(IntegrityError), api.engine.begin() as conn:
            conn.execute(text(f"DELETE FROM {table} WHERE id = :id"), {"id": identifier})
    assert api.inventory() == (12, 7)
    assert len(api.rows()) == 1


def force_failure(conn: Connection, table: str, operation: str, predicate: str = "true") -> None:
    conn.execute(
        text(f"""
        CREATE FUNCTION booking_fixture_failure() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'intentional rollback fixture';
        END;
        $$;
        CREATE TRIGGER booking_fixture_trigger BEFORE {operation} ON {table}
        FOR EACH ROW WHEN ({predicate}) EXECUTE FUNCTION booking_fixture_failure()
    """)
    )


@pytest.mark.parametrize(("table", "operation"), [("bookings", "INSERT"), ("events", "UPDATE")])
def test_booking_rolls_back_if_write_fails(
    booking_api: BookingApi, table: str, operation: str
) -> None:
    api = booking_api
    with api.engine.begin() as conn:
        assert conn.scalar(text(f"SELECT to_regclass('{table}')")) is not None
        force_failure(conn, table, operation)
    try:
        assert api.book(3).status_code == 500
        assert api.inventory() == (12, 10)
        assert not api.rows()
    finally:
        with api.engine.begin() as conn:
            conn.execute(text("DROP FUNCTION booking_fixture_failure() CASCADE"))


def test_cancellation_rolls_back_if_status_cannot_persist(booking_api: BookingApi) -> None:
    api = booking_api
    booking = create(api, 3)
    with api.engine.begin() as conn:
        force_failure(conn, "bookings", "UPDATE", "NEW.status = 'cancelled'")
    try:
        assert api.cancel(booking["id"]).status_code == 500
        assert api.inventory() == (12, 7)
        (row,) = api.rows()
        assert row.status == "confirmed" and row.cancelled_at is None
    finally:
        with api.engine.begin() as conn:
            conn.execute(text("DROP FUNCTION booking_fixture_failure() CASCADE"))


def race(*operations):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    start = Barrier(len(operations), timeout=5)

    def run(operation):
        start.wait()
        return operation()

    with ThreadPoolExecutor(max_workers=len(operations)) as pool:
        futures = [pool.submit(run, operation) for operation in operations]
        return [future.result(timeout=15) for future in futures]


def assert_balanced(api: BookingApi, capacity: int, baseline_unavailable: int) -> None:
    rows = api.rows()
    assert all(row.unit_price * row.tickets == row.total_price for row in rows)
    confirmed = sum(row.tickets for row in rows if row.status == "confirmed")
    assert api.inventory() == (capacity, capacity - baseline_unavailable - confirmed)


@pytest.mark.parametrize(
    ("remaining", "quantities", "successes"),
    [
        (1, [1, 1], 1),
        (10, [1] * 20, 10),
        (10, [6, 7, 8], 1),
    ],
)
def test_concurrency_booking_contention(
    booking_api: BookingApi, remaining: int, quantities: list[int], successes: int
) -> None:
    api = booking_api
    api.change(f"available_seats = {remaining}")
    responses = race(*(lambda n=n: api.book(n) for n in quantities))
    stats = sorted(response.status_code for response in responses)
    assert stats == [201] * successes + [409] * (len(quantities) - successes)
    assert len(api.rows()) == successes
    assert all(row.status == "confirmed" for row in api.rows())
    assert_balanced(api, 12, 12 - remaining)


def test_concurrency_double_cancellation(booking_api: BookingApi) -> None:
    api = booking_api
    booking = create(api, 3)
    results = race(lambda: api.cancel(booking["id"]), lambda: api.cancel(booking["id"]))
    assert sorted(response.status_code for response in results) == [200, 409]
    assert [row.status for row in api.rows()] == ["cancelled"]
    assert api.inventory() == (12, 10)


@pytest.mark.parametrize("other", ["book", "add-seats"])
def test_concurrency_cancellation_with_inventory_mutation(
    booking_api: BookingApi, other: str
) -> None:
    api = booking_api
    booking = create(api, 3)
    if other == "book":

        def mutation():
            return api.book(2)

        expected, capacity = 201, 12
    else:

        def mutation():
            return api.client.post(
                api.path + "/add-seats", json={"seats": 5}, headers=api.headers[2]
            )

        expected, capacity = 200, 17
    cancelled, changed = race(lambda: api.cancel(booking["id"]), mutation)
    assert (cancelled.status_code, changed.status_code) == (200, expected)
    assert [row.status for row in api.rows()] == (
        ["cancelled", "confirmed"] if other == "book" else ["cancelled"]
    )
    assert_balanced(api, capacity, 2)


@pytest.mark.parametrize(
    ("method", "suffix", "payload", "status", "capacity"),
    [
        ("POST", "/add-seats", {"seats": 5}, 200, 17),
        ("PUT", "", {"capacity": 1}, 422, 12),
        ("PUT", "", {"ticket_price": "40.30"}, 200, 12),
    ],
)
def test_concurrency_booking_with_admin_mutation(
    booking_api: BookingApi,
    method: str,
    suffix: str,
    payload: dict[str, object],
    status: int,
    capacity: int,
) -> None:
    api = booking_api
    admin, *bookings = race(
        lambda: api.client.request(method, api.path + suffix, json=payload, headers=api.headers[2]),
        lambda: api.book(2),
        lambda: api.book(3),
    )
    assert admin.status_code == status
    assert all(booking.status_code == 201 for booking in bookings)
    assert {str(row.id): (str(row.unit_price), str(row.total_price)) for row in api.rows()} == {
        res.json()["id"]: (res.json()["unit_price"], res.json()["total_price"]) for res in bookings
    }
    assert all(row.unit_price in {Decimal("125.50"), Decimal("40.30")} for row in api.rows())
    assert_balanced(api, capacity, 2)


def test_concurrency_booking_with_archival(booking_api: BookingApi) -> None:
    api = booking_api
    booked, archived = race(api.book, lambda: api.client.delete(api.path, headers=api.headers[2]))
    assert (booked.status_code, archived.status_code) in {(201, 409), (404, 204)}
    assert len(api.rows()) == int(booked.status_code == 201)
    with api.engine.connect() as conn:
        assert (
            conn.scalar(
                text("SELECT archived_at FROM events WHERE id = :id"),
                {
                    "id": api.event,
                },
            )
            is not None
        ) == (archived.status_code == 204)
    assert_balanced(api, 12, 2)


@pytest.mark.parametrize("cancel", [False, True])
def test_concurrency_request_waits_past_start(booking_api: BookingApi, cancel: bool) -> None:
    from concurrent.futures import ThreadPoolExecutor
    from time import monotonic, sleep

    api = booking_api
    booking_id = create(api, 3)["id"] if cancel else None
    with ThreadPoolExecutor(max_workers=1) as pool:
        with api.engine.begin() as blocker:
            start = blocker.scalar(
                text(
                    "UPDATE events SET starts_at = clock_timestamp() + interval '1.5 seconds' "
                    "WHERE id = :id RETURNING starts_at"
                ),
                {"id": api.event},
            )
            blocker_pid = blocker.scalar(text("SELECT pg_backend_pid()"))
            future = pool.submit(api.cancel, booking_id) if booking_id else pool.submit(api.book)
            deadline = monotonic() + 5
            with api.engine.connect().execution_options(isolation_level="AUTOCOMMIT") as observer:
                while not observer.scalar(
                    text(
                        "SELECT EXISTS (SELECT 1 FROM pg_stat_activity "
                        "WHERE :pid = ANY(pg_blocking_pids(pid)))"
                    ),
                    {"pid": blocker_pid},
                ):
                    assert not future.done(), "Request returned without waiting on the event"
                    assert monotonic() < deadline, "Request did not reach the event lock"
                    sleep(0.01)
                assert observer.scalar(text("SELECT clock_timestamp() < :start"), {"start": start})
            blocker.execute(text("SELECT pg_sleep_until(:start)"), {"start": start})
        assert future.result(timeout=10).status_code == 409
    assert api.inventory() == (12, 7 if cancel else 10)
    assert [row.status for row in api.rows()] == (["confirmed"] if cancel else [])


@pytest.mark.parametrize("cancel", [False, True])
def test_event_start_equality_is_rejected(
    booking_api: BookingApi, monkeypatch: pytest.MonkeyPatch, cancel: bool
) -> None:
    from scene_api import booking_service

    api = booking_api
    existing = create(api, 3) if cancel else None
    with api.engine.connect() as conn:
        start = conn.scalar(text("SELECT starts_at FROM events WHERE id = :id"), {"id": api.event})
    assert isinstance(start, datetime)
    monkeypatch.setattr(booking_service, "database_now", lambda _: start)
    response = api.cancel(existing["id"]) if existing else api.book()
    assert response.status_code == 409
    assert api.inventory() == (12, 7 if cancel else 10)
    assert [row.status for row in api.rows()] == (["confirmed"] if cancel else [])


def test_maximum_supported_booking_total_is_exact(booking_api: BookingApi) -> None:
    api = booking_api
    api.change("capacity = 1000000, available_seats = 1000000, ticket_price = 99999999.99")
    booking = create(api, 1_000_000)
    assert booking["total_price"] == "99999999990000.00"
    assert api.inventory() == (1_000_000, 0)
    rejected = api.client.post(api.path + "/add-seats", json={"seats": 1}, headers=api.headers[2])
    assert rejected.status_code == 422
    assert api.inventory() == (1_000_000, 0)
    assert api.cancel(booking["id"]).json()["total_price"] == booking["total_price"]
    assert api.inventory() == (1_000_000, 1_000_000)


def test_locked_reads_refresh_cached_event_and_booking(booking_api: BookingApi) -> None:
    from fastapi import HTTPException

    from scene_api.booking_service import cancel_booking, create_booking
    from scene_api.db.booking import Booking
    from scene_api.db.session import create_session_factory

    api = booking_api
    with create_session_factory(api.engine)() as stale:
        event = stale.get(Event, api.event)
        assert event is not None and event.available_seats == 10
        api.change("available_seats = 2, ticket_price = 49.10")
        with pytest.raises(HTTPException, match="enough seats"):
            create_booking(stale, api.event, api.user, 3)
        assert event.available_seats == 2
        stale.rollback()

        booking, _, _ = create_booking(stale, api.event, api.user, 2)
        assert booking.unit_price == Decimal("49.10")
        booking_id = booking.id
        assert stale.get(Booking, booking_id) is booking
        assert api.cancel(str(booking_id)).status_code == 200
        assert booking.status == "confirmed"
        with pytest.raises(HTTPException, match="already cancelled"):
            cancel_booking(stale, booking_id, api.user)
        assert booking.status == "cancelled"
    assert api.inventory() == (12, 2)
    assert [row.status for row in api.rows()] == ["cancelled"]


def test_concurrency_last_seat_requests_wait_on_distinct_backends(booking_api: BookingApi) -> None:
    from concurrent.futures import ThreadPoolExecutor
    from time import monotonic, sleep

    api = booking_api
    api.change("available_seats = 1")
    with ThreadPoolExecutor(max_workers=2) as pool:
        with api.engine.begin() as blocker:
            blocker.execute(
                text("SELECT id FROM events WHERE id = :id FOR UPDATE"), {"id": api.event}
            )
            requests = [pool.submit(api.book), pool.submit(api.book)]
            deadline = monotonic() + 5
            with api.engine.connect().execution_options(isolation_level="AUTOCOMMIT") as observer:
                while (
                    observer.scalar(
                        text("""
                    SELECT count(DISTINCT pid) FROM pg_stat_activity
                    WHERE application_name = :application AND wait_event_type = 'Lock'
                      AND query LIKE '%FOR UPDATE%'
                """),
                        {"application": f"scene-book-{api.event.hex}"},
                    )
                    != 2
                ):
                    assert not any(request.done() for request in requests)
                    assert monotonic() < deadline, (
                        "Expected two independent PostgreSQL lock waiters"
                    )
                    sleep(0.01)
        statuses = sorted(request.result(timeout=10).status_code for request in requests)
    assert statuses == [201, 409]
    assert len(api.rows()) == 1
    assert_balanced(api, 12, 11)


def test_concurrency_idempotent_booking_replays_even_after_cancellation(
    booking_api: BookingApi,
) -> None:
    api = booking_api
    headers = {**api.headers[0], "Idempotency-Key": "fixture-unique-key"}

    def book():
        return api.client.post(api.path + "/book", json={"tickets": 3}, headers=headers)

    first, second = race(book, book)
    assert first.status_code == second.status_code == 201
    assert first.json()["id"] == second.json()["id"]
    assert len(api.rows()) == 1
    assert api.inventory() == (12, 7)
    assert api.cancel(first.json()["id"]).status_code == 200
    replay = book()
    assert replay.json()["id"] == first.json()["id"]
    assert replay.json()["status"] == "cancelled"
    assert api.inventory() == (12, 10)
    assert (
        api.client.post(api.path + "/book", json={"tickets": 2}, headers=headers).status_code == 409
    )


def test_demo_accounts_share_a_percentage_budget_and_expire(booking_api: BookingApi) -> None:
    api = booking_api
    api.change("capacity = 20, available_seats = 18")
    with api.engine.begin() as conn:
        conn.execute(
            text(
                "UPDATE users SET is_demo=true, email=NULL, password_hash=NULL "
                "WHERE role='customer'"
            )
        )
    from typing import cast

    from fastapi import FastAPI

    cast(FastAPI, api.client.app).state.settings.demo_auth_enabled = True
    first = create(api, 4)
    assert api.book(1, account=1).status_code == 409
    assert api.book(5, account=2).status_code == 201
    with api.engine.begin() as conn:
        conn.execute(
            text(
                "UPDATE bookings SET expires_at = clock_timestamp() - interval '1 second' "
                "WHERE id = :id"
            ),
            {"id": first["id"]},
        )
    assert api.book(4, account=1).status_code == 201
    assert api.inventory() == (20, 9)
    assert api.history().json()["items"][0]["cancellation_reason"] == "demo_expired"
    assert api.cancel(first["id"]).status_code == 409


def test_concurrency_demo_cleanup_and_booking_restore_once(booking_api: BookingApi) -> None:
    from typing import cast

    from fastapi import FastAPI

    from scene_api.demo_inventory import cleanup

    api = booking_api
    cast(FastAPI, api.client.app).state.settings.demo_auth_enabled = True
    api.change("capacity = 25, available_seats = 23")
    with api.engine.begin() as conn:
        conn.execute(
            text("UPDATE users SET is_demo=true, email=NULL, password_hash=NULL WHERE id=:id"),
            {"id": api.user},
        )
    demo = create(api, 4)
    assert api.book(5).status_code == 409
    assert api.book(2, account=1).status_code == 201
    with api.engine.begin() as conn:
        conn.execute(
            text(
                "UPDATE bookings SET expires_at = clock_timestamp() - interval '1 second' "
                "WHERE id=:id"
            ),
            {"id": demo["id"]},
        )

    def sweep():
        with Session(api.engine) as session:
            return cleanup(session)

    booked, first, second, cancelled = race(
        lambda: api.book(3, account=1), sweep, sweep, lambda: api.cancel(demo["id"])
    )
    assert booked.status_code == 201
    assert cancelled.status_code in (200, 409)
    assert first + second <= 4
    assert sweep() == 0
    rows = api.rows()
    assert [row.status for row in rows] == ["cancelled", "confirmed", "confirmed"]
    assert rows[0].cancellation_reason == "demo_expired"
    assert_balanced(api, 25, 2)


def test_concurrency_demo_user_budget_across_events(booking_api: BookingApi) -> None:
    from typing import cast

    from fastapi import FastAPI

    api = booking_api
    settings = cast(FastAPI, api.client.app).state.settings
    settings.demo_auth_enabled = True
    settings.demo_max_active_tickets_per_user = 4
    other = uuid4()
    api.change("capacity=25, available_seats=23")
    with api.engine.begin() as conn:
        conn.execute(
            text("UPDATE users SET is_demo=true, email=NULL, password_hash=NULL WHERE id=:id"),
            {"id": api.user},
        )
        conn.execute(
            text("""
            INSERT INTO events (id, code, name, description, venue, city, category, starts_at,
                                ticket_price, capacity, available_seats)
            SELECT :other, :code, name, description, venue, city, category, starts_at,
                   ticket_price, capacity, available_seats FROM events WHERE id=:id
        """),
            {"other": other, "code": other.hex.upper(), "id": api.event},
        )
    try:
        results = race(
            lambda: api.book(4),
            lambda: api.client.post(
                f"/api/events/{other}/book",
                json={"tickets": 4},
                headers=api.headers[0],
            ),
        )
        assert sorted(response.status_code for response in results) == [201, 409]
        with api.engine.connect() as conn:
            assert (
                conn.scalar(
                    text("SELECT sum(tickets) FROM bookings WHERE user_id=:id"), {"id": api.user}
                )
                == 4
            )
    finally:
        with api.engine.begin() as conn:
            conn.execute(text("DELETE FROM bookings WHERE event_id=:id"), {"id": other})
            conn.execute(text("DELETE FROM events WHERE id=:id"), {"id": other})


def test_expiration_rolls_back_when_inventory_write_fails(booking_api: BookingApi) -> None:
    from sqlalchemy.exc import DBAPIError

    from scene_api.demo_inventory import cleanup

    api = booking_api
    booking = create(api, 2)
    with api.engine.begin() as conn:
        conn.execute(
            text("UPDATE users SET is_demo=true, email=NULL, password_hash=NULL WHERE id=:id"),
            {"id": api.user},
        )
        conn.execute(
            text("UPDATE bookings SET expires_at=clock_timestamp() WHERE id=:id"),
            {"id": booking["id"]},
        )
        force_failure(conn, "events", "UPDATE")
    try:
        with Session(api.engine) as session, pytest.raises(DBAPIError):
            cleanup(session)
        assert api.inventory() == (12, 8)
        assert api.rows()[0].status == "confirmed"
    finally:
        with api.engine.begin() as conn:
            conn.execute(text("DROP FUNCTION booking_fixture_failure() CASCADE"))
    with Session(api.engine) as session:
        assert cleanup(session) == 2
    assert api.inventory() == (12, 10)
