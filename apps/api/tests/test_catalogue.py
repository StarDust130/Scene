from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from unittest.mock import Mock

import pytest
from sqlalchemy import text
from test_bookings import BookingApi, booking_api  # noqa: F401


@pytest.fixture
def cinema(booking_api: BookingApi):  # noqa: F811
    api = booking_api
    try:
        yield api
    finally:
        with api.engine.begin() as c:
            if c.scalar(text("select to_regclass('screenings')")):
                c.execute(text("TRUNCATE movies, cinemas, provider_usage CASCADE"))
                c.execute(
                    text(
                        "DELETE FROM bookings WHERE event_id IN "
                        "(SELECT id FROM events WHERE is_simulated)"
                    )
                )
                c.execute(text("DELETE FROM events WHERE is_simulated"))


def admin(api: BookingApi, operation: str, **payload):
    return api.client.post("/api/cinema/" + operation, json=payload, headers=api.headers[2])


def catalogue(api: BookingApi, city: str = ""):
    result = api.client.get("/api/cinema", params={"city": city}, headers=api.headers[0])
    assert result.status_code == 200, result.text
    return result.json()


def test_generation_resumes_after_interrupted_screen(cinema: BookingApi, monkeypatch, capsys):
    from sqlalchemy.orm import Session

    from scene_api import catalogue as generator

    assert admin(cinema, "fixtures").is_success
    original = generator.schedule
    calls = 0

    def interrupted(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 25:
            raise RuntimeError("interrupted")
        return original(*args, **kwargs)

    monkeypatch.setattr(generator, "schedule", interrupted)
    with Session(cinema.engine) as session, pytest.raises(RuntimeError):
        generator.generate(session)
    with cinema.engine.connect() as connection:
        committed = connection.scalar(text("SELECT count(*) FROM screenings"))
    assert committed > 0
    assert "committed" in capsys.readouterr().out
    monkeypatch.setattr(generator, "schedule", original)
    with Session(cinema.engine) as session:
        assert generator.generate(session) > 0
        assert generator.generate(session) == 0


def test_generation_stops_at_the_deadline(cinema: BookingApi):
    from sqlalchemy.orm import Session

    from scene_api import catalogue as generator

    assert admin(cinema, "fixtures").is_success
    with cinema.engine.connect() as connection:
        before = connection.scalar(text("SELECT count(*) FROM screenings"))
    with Session(cinema.engine) as session:
        created = generator.generate(session, deadline=datetime.now(UTC) - timedelta(seconds=1))
    with cinema.engine.connect() as connection:
        after = connection.scalar(text("SELECT count(*) FROM screenings"))
    assert created == 0
    assert after == before


def test_offline_schedule_and_permissions(cinema: BookingApi):
    a = cinema
    assert a.client.post("/api/cinema/fixtures", headers=a.headers[0]).status_code == 403
    assert admin(a, "fixtures").is_success
    assert admin(a, "fixtures").is_success
    data = catalogue(a)
    assert len(data["movies"]) >= 20 and len(data["cinemas"]) == 9
    assert all(c["source"] == "OpenStreetMap" for c in data["cinemas"])
    barrier = Barrier(2)

    def generate(_: int):
        barrier.wait(5)
        return admin(a, "generate").json()["created"]

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(generate, range(2), timeout=20))[0] == 0
    shows = catalogue(a, "Mumbai")["shows"]
    assert len(shows) >= 42 and all(s["city"] == "Mumbai" for s in shows)
    show = shows[0]
    listing = a.client.get("/api/events/search?exclude_screenings=true", headers=a.headers[0])
    assert listing.status_code == 200
    assert not {s["id"] for s in shows}.intersection(e["id"] for e in listing.json()["items"])
    assert (
        admin(
            a,
            "screenings",
            screen_id=show["screen_id"],
            movie_id=show["movie_id"],
            starts_at=show["starts_at"],
            price="55.20",
        ).status_code
        == 409
    )
    url = "/api/events/" + show["id"]
    assert a.client.put(url, headers=a.headers[2], json={"ticket_price": "45.60"}).is_success
    assert (
        a.client.post(url + "/book", headers=a.headers[0], json={"tickets": 2}).status_code == 201
    )
    assert a.client.delete("/api/events/" + shows[1]["id"], headers=a.headers[2]).is_success
    assert admin(a, "generate").json()["created"] == 0
    saved = catalogue(a, "Mumbai")["shows"]
    assert len(saved) == len(shows) - 1 and saved[0]["available_seats"] == show["capacity"] - 2
    assert saved[0]["ticket_price"] == "45.60"


def test_provider_cache_and_manual_schedule(cinema: BookingApi, monkeypatch: pytest.MonkeyPatch):
    from scene_api import providers

    fetch = Mock(return_value={"id": "tt0816692", "title": "Interstellar", "runtime": 169})
    monkeypatch.setattr(providers, "lookup", fetch)
    from pydantic import SecretStr

    monkeypatch.setattr(cinema.client.app.state.settings, "omdb_api_key", SecretStr("fixture"))
    for _ in range(2):
        assert admin(cinema, "import", query="tt0816692").is_success
    assert fetch.call_count == 1
    assert len(catalogue(cinema)["movies"]) == 1
    assert admin(cinema, "cinemas", name="Example", city="Unknown").status_code == 422
    venue = admin(cinema, "cinemas", name="Example", city="Delhi").json()
    screen = admin(
        cinema, "screens", cinema_id=venue["id"], name="Studio", rows=3, blocks=[3, 4]
    ).json()
    start = datetime.now(UTC) + timedelta(days=3)

    def create(offset: int):
        return admin(
            cinema,
            "screenings",
            movie_id="tt0816692",
            screen_id=screen["id"],
            starts_at=(start + timedelta(minutes=offset)).isoformat(),
            price="120.35",
        )

    assert create(0).is_success
    assert create(180).status_code == 409
    assert create(200).is_success
    assert catalogue(cinema)["shows"][0]["capacity"] == 21


def test_show_counts_and_release_guard(cinema: BookingApi):
    api = cinema
    assert admin(api, "fixtures").is_success
    with api.engine.begin() as c:
        c.execute(
            text("""update movies set details=details||'{"india":"2099-01-01"}'::jsonb
        where id='tt0816692'""")
        )
    d = catalogue(api)
    screen = d["screens"][0]
    payload = dict(
        movie_id="tt0816692",
        screen_id=screen["id"],
        price="220",
        starts_at=(datetime.now(UTC) + timedelta(days=2)).isoformat(),
    )
    assert admin(api, "screenings", **payload).status_code == 409
    payload["starts_at"] = "2099-01-01T20:00:00+05:30"
    event = admin(api, "screenings", **payload).json()["id"]
    assert api.client.post(
        "/api/events/" + event + "/book", headers=api.headers[0], json={"tickets": 2}
    ).is_success
    assert catalogue(api)["shows"][0].get("reserved") is None
    summary = api.client.get("/api/cinema", headers=api.headers[2]).json()
    assert summary["shows"][0]["reserved"] == 2


def test_local_weekend_series_is_renewable(cinema: BookingApi):
    from sqlalchemy.orm import Session

    from scene_api.catalogue import IST, community

    now = datetime.now(IST)
    with Session(cinema.engine) as session:
        for _ in range(2):
            community(session, now, True)
        session.commit()
        rows = session.execute(
            text("select starts_at,poster_url from events where code like 'CITY-BEN-%'")
        ).all()
        assert len(rows) == 9
        assert sum(start.astimezone(IST).weekday() >= 5 for start, _ in rows) == 4
        assert len({poster for _, poster in rows if poster}) == 4


def test_editorial_poster_survives_refresh_and_reaches_existing_screenings(
    cinema: BookingApi, monkeypatch: pytest.MonkeyPatch
):
    from pydantic import SecretStr

    from scene_api import providers

    assert admin(cinema, "season").is_success
    initial = next(m for m in catalogue(cinema)["movies"] if m["id"] == "tt38840418")
    screen = catalogue(cinema)["screens"][0]
    show = admin(
        cinema,
        "screenings",
        movie_id=initial["id"],
        screen_id=screen["id"],
        starts_at=(datetime.now(UTC) + timedelta(days=2)).isoformat(),
        price="175.00",
    )
    assert show.status_code == 200, show.text
    event_id = show.json()["id"]
    with cinema.engine.begin() as db:
        db.execute(text("UPDATE events SET poster_url = NULL WHERE id = :id"), {"id": event_id})
    monkeypatch.setattr(cinema.client.app.state.settings, "omdb_api_key", SecretStr("fixture"))
    monkeypatch.setattr(
        providers,
        "lookup",
        lambda *_: {
            "id": initial["id"],
            "title": "Eetha",
            "poster": "https://example.com/press-photo.jpg",
        },
    )
    refreshed = admin(cinema, "import", query=initial["id"], refresh=True)
    assert refreshed.is_success
    assert refreshed.json()["poster"] == initial["poster"]
    path = "/api/events/" + event_id
    headers = cinema.headers[0]
    assert cinema.client.get(path, headers=headers).json()["poster_url"] == initial["poster"]
    ticket = cinema.client.post(path + "/book", headers=headers, json={"tickets": 1})
    assert ticket.status_code == 201, ticket.text
    assert ticket.json()["poster_url"] == initial["poster"]
