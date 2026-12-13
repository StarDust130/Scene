from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session
from test_bookings import BookingApi, booking_api, race  # noqa: F401
from test_catalogue import admin, cinema  # noqa: F401

from scene_api.demo_inventory import cleanup


@pytest.fixture
def show(cinema: BookingApi):  # noqa: F811
    api = cinema
    assert admin(api, "fixtures").is_success
    venue = admin(api, "cinemas", city="Mumbai", name="Sample").json()
    layout = admin(api, "screens", cinema_id=venue["id"], name="Main", rows=2, blocks=[2, 3]).json()
    ids = []
    for day in [1, 2]:
        row = admin(
            api,
            "screenings",
            movie_id="tt0816692",
            screen_id=layout["id"],
            price="100.05",
            starts_at=(datetime.now(UTC) + timedelta(days=day)).isoformat(),
        )
        ids.append(UUID(row.json()["id"]))
    a, b = [replace(api, event=i) for i in ids]
    yield a, b, api, layout["id"], venue["id"]


def seats(a: BookingApi):
    return a.client.get(a.path, headers=a.headers[0]).json()["seating"]["seats"]


def reserve(a: BookingApi, ids: list[str] | None, account=0, key=None, **fields):
    headers = a.headers[account].copy()
    if key:
        headers["Idempotency-Key"] = key
    data = {"tickets": len(ids) if ids else 1, **fields}
    if ids is not None:
        data["seat_ids"] = ids
    return a.client.post(a.path + "/book", headers=headers, json=data)


def balanced(a: BookingApi, active: int, released=0):
    assert a.inventory() == (10, 10 - active)
    with a.engine.connect() as c:
        args = {"id": a.event}
        assert c.scalar(text("select count(*) from screening_seats where event_id=:id"), args) == 10
        assert c.execute(
            text("""select count(*) filter(where released_at is null),
         count(*) filter(where released_at is not null) from booking_seats where event_id=:id"""),
            args,
        ).one() == (active, released)
        assert (
            c.scalar(
                text("""select coalesce(sum(tickets),0) from bookings
            where event_id=:id and status='confirmed'"""),
                args,
            )
            == active
        )


def test_explicit_and_automatic_assignment(show):
    a, b, g, screen, venue = show
    ids = [x["id"] for x in seats(a)]
    assert len(ids) == 10
    assert reserve(g, [ids[0]]).status_code == 422
    for group in [[], [ids[0], ids[0]], ["bad"], [str(uuid4())], [seats(b)[0]["id"]]]:
        assert reserve(a, group).status_code in [409, 422]
    assert reserve(a, ids[:2], tickets=1).status_code == 422
    assert reserve(a, ids[:2], expected_price="100.00").status_code == 409
    balanced(a, 0)
    first = reserve(a, [ids[0], ids[-1]], key="row")
    assert first.status_code == 201
    assert first.json()["seat_labels"] == ["A1", "B5"] and first.json()["total_price"] == "200.10"
    assert reserve(a, [ids[-1], ids[0]], key="row").json()["id"] == first.json()["id"]
    assert reserve(a, ids[:2], key="row").status_code == 409
    assert reserve(a, None, tickets=2, key="row").status_code == 409
    assert reserve(a, ids[:2]).status_code == 409
    assert a.book(3).json()["seat_labels"] == ["A3", "A4", "A5"]
    assert (
        a.client.post(a.path + "/add-seats", headers=a.headers[2], json={"seats": 1}).status_code
        == 409
    )
    assert a.client.delete(a.path, headers=a.headers[2]).status_code == 409
    assert admin(
        a, "screens", id=screen, cinema_id=venue, name="Main", rows=1, blocks=[1]
    ).is_success
    assert (
        admin(a, "screens", id=screen, cinema_id=venue, name="Main", rows=0, blocks=[2]).status_code
        == 422
    )
    balanced(a, 5)
    assert a.cancel(first.json()["id"], 1).status_code == 404
    cancels = race(*[lambda: a.cancel(first.json()["id"]) for _ in range(2)])
    assert sorted(r.status_code for r in cancels) == [200, 409]
    assert a.cancel(first.json()["id"]).status_code == 409
    balanced(a, 3, 2)
    assert reserve(a, [ids[0], ids[-1]], account=1).status_code == 201
    replay = reserve(a, [ids[0], ids[-1]], key="row").json()
    assert replay["status"] == "cancelled" and replay["seat_labels"] == ["A1", "B5"]
    assert a.history().json()["items"][-1]["seat_labels"] == ["A1", "B5"]
    balanced(a, 5, 2)


@pytest.mark.parametrize("mode", ["same", "overlap", "disjoint", "last", "key"])
def test_concurrency_seats(show, mode):
    a = show[0]
    ids = [x["id"] for x in seats(a)]
    if mode == "last":
        assert reserve(a, ids[2:]).status_code == 201
    key = "again" if mode == "key" else None
    other = {"disjoint": ids[2:4], "overlap": ids[1:3], "last": None}.get(mode, ids[:2])
    answers = race(
        lambda: reserve(a, ids[:2], key=key),
        lambda: reserve(a, other, 0 if key else 1, key, tickets=2),
    )
    assert sorted(r.status_code for r in answers) == (
        [201, 201] if mode in ("key", "disjoint") else [201, 409]
    )
    if key:
        assert answers[0].json()["id"] == answers[1].json()["id"]
    balanced(a, {"last": 10, "disjoint": 4}.get(mode, 2))


@pytest.mark.parametrize("table", ["bookings", "booking_seats"])
def test_rollback(show, table):
    a = show[0]
    ids = [x["id"] for x in seats(a)]
    with a.engine.begin() as c:
        c.execute(text(f"ALTER TABLE {table} ADD CONSTRAINT fail_write CHECK (false) NOT VALID"))
    try:
        assert reserve(a, ids[:3]).status_code == 500
        balanced(a, 0)
        assert not a.rows()
    finally:
        with a.engine.begin() as c:
            c.execute(text(f"ALTER TABLE {table} DROP CONSTRAINT fail_write"))


def test_concurrency_demo_release(show):
    a = show[0]
    a.client.app.state.settings.demo_auth_enabled = True
    with a.engine.begin() as c:
        c.execute(
            text("update users set is_demo=true,email=null,password_hash=null where id=:u"),
            {"u": a.user},
        )
    ids = [x["id"] for x in seats(a)]
    assert reserve(a, ids[:3]).status_code == 409
    first = reserve(a, ids[:2]).json()
    with a.engine.begin() as c:
        c.execute(
            text("update bookings set expires_at=clock_timestamp() where id=:id"),
            {"id": first["id"]},
        )

    def sweep():
        with Session(a.engine) as db:
            return cleanup(db)

    booked, cancel, *_ = race(
        lambda: reserve(a, ids[:2], 1), lambda: a.cancel(first["id"]), sweep, sweep
    )
    assert booked.status_code == 201 and cancel.status_code in [200, 409]
    assert sweep() == 0
    balanced(a, 2, 2)
    assert a.history().json()["items"][0]["cancellation_reason"] == "demo_expired"


def test_concurrency_waiting_seat_expires(show):
    from concurrent.futures import ThreadPoolExecutor
    from time import monotonic

    a = show[0]
    chosen = seats(a)[0]["id"]
    with ThreadPoolExecutor(max_workers=1) as pool:
        with a.engine.begin() as conn:
            pid = conn.scalar(text("select pg_backend_pid()"))
            conn.execute(text("select id from events where id=:e for update"), {"e": a.event})
            future = pool.submit(reserve, a, [chosen])
            deadline = monotonic() + 5
            with a.engine.connect() as observer:
                while not observer.scalar(
                    text("""select exists(select from pg_stat_activity
                  where :pid=any(pg_blocking_pids(pid)))"""),
                    {"pid": pid},
                ):
                    assert monotonic() < deadline and not future.done()
            conn.execute(
                text("update events set starts_at=clock_timestamp() where id=:e"), {"e": a.event}
            )
        assert future.result(10).status_code == 409
    balanced(a, 0)


def test_database_rejects_cross_event_and_double_allocation(show):
    from sqlalchemy.exc import IntegrityError

    a, b = show[:2]
    ids = [s["id"] for s in seats(a)]
    assert reserve(a, [ids[0]]).is_success
    other = reserve(a, [ids[1]]).json()["id"]
    for foreign in [ids[0], seats(b)[0]["id"]]:
        with pytest.raises(IntegrityError), a.engine.begin() as c:
            c.execute(
                text("""insert into booking_seats(event_id,booking_id,seat_id)
             values(:event,:booking,:seat)"""),
                {"event": a.event, "booking": other, "seat": foreign},
            )
    balanced(a, 2)


def test_null_seat_selection_is_not_an_auto_booking(show):
    a = show[0]
    assert (
        a.client.post(
            a.path + "/book", json={"tickets": 1, "seat_ids": None}, headers=a.headers[0]
        ).status_code
        == 422
    )
    balanced(a, 0)


def test_current_season(cinema: BookingApi):  # noqa: F811
    from test_catalogue import catalogue

    a = cinema
    assert a.client.get("/api/cinema/overview", headers=a.headers[0]).status_code == 403
    assert admin(a, "season").is_success
    assert admin(a, "generate").json()["created"] > 300
    data = catalogue(a)
    assert len(data["cinemas"]) >= 15 and all(c["city"] == "Bengaluru" for c in data["cinemas"])
    assert len(data["movies"]) >= 10 and all(m["india"] for m in data["movies"])
    schedules = {}
    for s in data["shows"]:
        start = datetime.fromisoformat(s["starts_at"])
        assert (start + timedelta(hours=5, minutes=30)).date().isoformat() >= next(
            m["india"] for m in data["movies"] if m["id"] == s["movie_id"]
        )
        previous = schedules.get(s["screen_id"])
        assert not previous or start >= previous
        schedules[s["screen_id"]] = start + timedelta(minutes=s["duration"])
    s = data["shows"][0]
    b = replace(a, event=UUID(s["id"]))
    blocked = [x["id"] for x in seats(b) if x["booked"]]
    assert len(blocked) == s["capacity"] - s["available_seats"] > 0
    assert reserve(b, blocked[:1]).status_code == 409
    report = a.client.get("/api/cinema/analytics", headers=a.headers[2]).json()
    assert report["inventory"]["blocked"] >= len(blocked)
    assert report["totals"]["confirmed"] == 0
    assert report["totals"]["tickets"] == 0
    assert report["totals"]["value"] == "0"
    order = reserve(b, None, key="auto", tickets=2).json()
    assert not set(order["seat_ids"]).intersection(blocked)
    assert reserve(b, None, key="auto", tickets=2).json()["id"] == order["id"]
    assert admin(a, "generate").json()["created"] == 0
    assert b.inventory() == (s["capacity"], s["available_seats"] - 2)
    assert b.cancel(order["id"]).is_success
    assert [x["id"] for x in seats(b) if x["booked"]] == blocked
    assert b.inventory() == (s["capacity"], s["available_seats"])


def test_history_sections_and_status(show):
    b, *_ = show

    def items(section: str):
        return b.client.get("/api/bookings/me?section=" + section, headers=b.headers[0]).json()[
            "items"
        ]

    first = reserve(b, None).json()
    assert len(items("upcoming")) == 1
    assert items("past") == items("cancelled") == []
    assert b.cancel(first["id"]).is_success
    assert len(items("cancelled")) == 1
    assert not items("upcoming")
    response = b.client.get("/api/events/search?availability=sold", headers=b.headers[2])
    assert response.status_code == 200
    assert not any(x["available_seats"] for x in response.json()["items"])
