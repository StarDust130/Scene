"""Catalogue maintenance and screening rules. All schedule writers share one short mutex."""

import csv
import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import NAMESPACE_URL, uuid4, uuid5
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from . import providers, seats
from .config import Settings
from .db.cinema import Cinema, Movie, ProviderUsage, Screen, Screening
from .db.event import Event
from .inventory import database_now
from .seed_events import EVENTS

IST = ZoneInfo("Asia/Kolkata")
ROOT = Path(__file__).parent
CLASSICS = {"tt0017925", "tt0015324", "tt0014429", "tt0012349", "tt0015864"}


def serialize(session: Session):
    # Serialize writers to this catalogue, including when schemas share a database.
    session.execute(
        text("SELECT pg_advisory_xact_lock(5134402, 'screenings'::regclass::oid::integer)")
    )


def manifest():
    with (ROOT / "films.csv").open() as file:
        return list(csv.DictReader(file))


def import_cinemas(session: Session, regions: dict[str, list[dict[str, Any]]]):
    serialize(session)
    for city, features in regions.items():
        for venue in providers.cinemas(city, features)[:25]:
            added = session.scalar(
                insert(Cinema).values(**venue).on_conflict_do_nothing().returning(Cinema.id)
            )
            if added:
                session.add(
                    Screen(
                        id=uuid5(NAMESPACE_URL, added),
                        cinema_id=added,
                        name="Screen 1",
                        rows=7,
                        blocks=[3, 6, 3],
                    )
                )
    session.commit()


def fixtures(session: Session):
    stories = json.loads((ROOT / "stories.json").read_text())
    for row in manifest():
        trailer = row.pop("trailer") or None
        details: dict[str, Any] = dict(row)
        details["actors"], details["plot"] = stories[row["id"]]
        details["runtime"] = int(row["runtime"])
        if row["id"] in CLASSICS:
            details["poster"] = f"/classics/{row['id']}.webp"
        session.execute(
            insert(Movie)
            .values(id=row["id"], details=details, trailer=trailer)
            .on_conflict_do_nothing()
        )
    import_cinemas(session, json.loads((ROOT / "cinemas.json").read_text()))


def fetch_movie(
    session: Session, settings: Settings, query: str, save: bool, refresh: bool = False
):
    cached = session.scalar(
        select(Movie).where(
            (Movie.id == query) | (func.lower(Movie.details["title"].astext) == query.lower())
        )
    )
    now = datetime.now(UTC)
    if (
        cached
        and cached.synced_at
        and not refresh
        and now - cached.synced_at < timedelta(days=settings.omdb_cache_days)
    ):
        return localize(cached.details)
    key = settings.omdb_api_key
    if not key or not key.get_secret_value().strip():
        raise providers.ProviderError("OMDb is not configured")
    if not settings.omdb_daily_budget:
        raise providers.ProviderError("OMDb disabled")
    count = session.scalar(
        insert(ProviderUsage)
        .values(day=now.date(), requests=1)
        .on_conflict_do_update(
            index_elements=["day"],
            set_={"requests": ProviderUsage.requests + 1},
            where=ProviderUsage.requests < settings.omdb_daily_budget,
        )
        .returning(ProviderUsage.requests)
    )
    session.commit()
    if not count:
        raise providers.ProviderError("Daily Scene lookup limit reached")
    details = localize(providers.lookup(query, key.get_secret_value().strip()))
    if save:
        fields = {"details": details, "synced_at": now}
        session.execute(
            insert(Movie)
            .values(
                id=details["id"],
                trailer=next(
                    (r["trailer"] or None for r in releases() if r["id"] == details["id"]), None
                ),
                **fields,
            )
            .on_conflict_do_update(index_elements=["id"], set_=fields)
        )
        session.commit()
    return details


def conflict(message: str):
    raise HTTPException(409, message)


def schedule(
    session: Session,
    screen: Screen,
    movie: Movie,
    start: datetime,
    price: Decimal,
    language: str,
    presentation: str,
    occurrence: str | None = None,
    existing_slots: list[tuple[datetime, int]] | None = None,
) -> Event | None:
    venue = session.get_one(Cinema, screen.cinema_id)
    if not venue.active or not screen.active:
        conflict("Inactive cinema or screen.")
    if movie.details.get("india", "") > start.astimezone(IST).date().isoformat():
        conflict("Screening precedes the Indian release.")
    duration = (movie.details.get("runtime") or 240) + 25
    existing = (
        existing_slots
        if existing_slots is not None
        else session.execute(
            select(Event.starts_at, Screening.duration)
            .join(Screening, Screening.event_id == Event.id)
            .where(
                Screening.screen_id == screen.id,
                Event.archived_at.is_(None),
                Event.starts_at.between(start - timedelta(days=1), start + timedelta(days=1)),
            )
        )
    )
    for time, minutes in existing:
        if time < start + timedelta(minutes=duration) and start < time + timedelta(minutes=minutes):
            if occurrence:
                return None
            conflict("Screen occupied during this time, including 25 minutes for turnaround.")
    capacity = screen.rows * sum(screen.blocks)
    event_id = uuid5(NAMESPACE_URL, occurrence) if occurrence else uuid4()
    event = Event(
        id=event_id,
        code="SC-" + event_id.hex[:27].upper(),
        name=movie.details["title"],
        description=movie.details.get("plot") or "Simulated movie screening.",
        category="movie",
        poster_url=movie.details.get("poster"),
        starts_at=start,
        venue=venue.name,
        city=venue.city,
        capacity=capacity,
        available_seats=capacity,
        ticket_price=price,
        is_simulated=True,
    )
    session.add(event)
    session.flush()
    show = Screening(
        event_id=event.id,
        screen_id=screen.id,
        movie_id=movie.id,
        rows=screen.rows,
        blocks=screen.blocks,
        duration=duration,
        language=language,
        presentation=presentation,
        occurrence=occurrence,
    )
    session.add(show)
    session.flush()
    blocked = 0
    if occurrence and movie.details.get("india") and capacity > 10:
        blocked = min(
            capacity - 6, capacity * [12, 18, 27, 35, 85, 14, 29][event_id.int % 7] // 100
        )
        event.available_seats -= blocked
    seats.build(session, show, blocked)
    if existing_slots is not None:
        existing_slots.append((start, duration))
    return event


WEEKEND = (
    (
        "Bengaluru",
        "concert",
        "Rain City Sessions",
        "Glasshouse Yard",
        "An outdoor set of mellow guitar, keys and improvised percussion.",
        "725",
        310,
    ),
    (
        "Bengaluru",
        "sports",
        "Lakeside Relay",
        "Juniper Track",
        "Watch four local running teams take on a twilight relay.",
        "240",
        520,
    ),
    (
        "Bengaluru",
        "comedy",
        "No Notes Allowed",
        "Basement No. 8",
        "A small-room improv show built from the audience’s suggestions.",
        "399",
        68,
    ),
    (
        "Bengaluru",
        "theatre",
        "A House of Paper",
        "Indigo Studio",
        "A family story told through shadow puppets and live cello.",
        "580",
        110,
    ),
)


def community(session: Session, now: datetime, local: bool = False):
    for city in ["Bengaluru"] if local else providers.CENTRES:
        for index, (_, category, title, venue, description, price, capacity) in enumerate(
            EVENTS[1:] + (WEEKEND if local else ())
        ):
            weekday = index if index < 5 else 5 + (index - 5) % 2
            start = now.replace(
                hour=20 if index >= 7 else 18, minute=30, second=0, microsecond=0
            ) + timedelta(days=(weekday - now.weekday()) % 7)
            if start <= now:
                start += timedelta(days=7)
            code = f"CITY-{city[:3].upper()}-{index}-{start:%Y%m%d}"
            session.execute(
                insert(Event)
                .values(
                    code=code,
                    poster_url=f"/art/weekend-{category}.svg" if index >= 5 else None,
                    city=city,
                    category=category,
                    name=title,
                    description=description,
                    venue=venue,
                    ticket_price=Decimal(price),
                    capacity=capacity,
                    available_seats=capacity,
                    is_simulated=True,
                    starts_at=start,
                )
                .on_conflict_do_nothing()
            )


def generate(session: Session, deadline: datetime | None = None) -> int:
    serialize(session)
    now = database_now(session).astimezone(IST)
    current = list(
        session.scalars(
            select(Movie)
            .where(Movie.details["india"].astext.is_not(None))
            .order_by(Movie.id)
            .limit(20)
        )
    )
    if current:
        return generate_city(session, now, current, deadline)
    movies = session.scalars(select(Movie).order_by(Movie.id).limit(30)).all()
    screens = session.scalars(
        select(Screen)
        .join(Cinema)
        .where(Screen.active, Cinema.active)
        .order_by(Cinema.city, Screen.id)
        .limit(18)
    ).all()
    if not movies or not screens:
        conflict("Import movies and cinemas first.")
    count = 0
    for index, screen in enumerate(screens):
        if deadline is not None and datetime.now(UTC) >= deadline:
            break
        serialize(session)
        taken = set(
            session.scalars(
                select(Screening.occurrence).where(
                    Screening.screen_id == screen.id, Screening.occurrence.is_not(None)
                )
            )
        )
        existing_slots = [
            (start, duration)
            for start, duration in session.execute(
                select(Event.starts_at, Screening.duration)
                .join(Screening, Screening.event_id == Event.id)
                .where(Screening.screen_id == screen.id, Event.archived_at.is_(None))
            )
        ]
        for day in range(8):
            if deadline is not None and datetime.now(UTC) >= deadline:
                break
            for slot, hour in enumerate([10, 15, 20]):
                if deadline is not None and datetime.now(UTC) >= deadline:
                    break
                start = now.replace(hour=hour, minute=0, second=0, microsecond=0) + timedelta(
                    days=day
                )
                key = f"{screen.id}:{start.isoformat()}"
                if key in taken or not now < start <= now + timedelta(days=7):
                    continue
                movie = movies[(start.toordinal() * 3 + slot + index * 10) % len(movies)]
                language = movie.details.get("language", "Original").split(",")[0]
                if schedule(
                    session,
                    screen,
                    movie,
                    start,
                    Decimal(180 + slot * 70),
                    language,
                    "2D",
                    key,
                    existing_slots,
                ):
                    count += 1
        session.commit()
        print(
            f"Screen {index + 1}/{len(screens)} committed ({count} screenings created)", flush=True
        )
    serialize(session)
    community(session, now)
    session.commit()
    return count


def releases():
    with (ROOT / "season.csv").open() as file:
        return list(csv.DictReader(file))


def localize(details: dict[str, Any]):
    row = next((r for r in releases() if r["id"] == details["id"]), None)
    if not row:
        return details
    row.pop("trailer")
    result = {**row, **details, "india": row["india"], "language": row["language"]}
    result["title"] = row["title"]
    for field in ("released", "awards", "box_office", "votes", "rating", "tomatoes", "metascore"):
        result.pop(field, None)
    if row["id"] in {"tt21357150", "tt31378509", "tt28228084"}:
        for field in ("runtime", "certificate"):
            result.pop(field, None)
    if row["id"] == "tt31378509":
        result.pop("writer", None)
    if row["id"] == "tt21357150":
        result.pop("runtime", None)
        result["writer"] = "Stephen McFeely, Michael Waldron"
        result["director"] = "Anthony Russo, Joe Russo"
        result["actors"] = (
            "Robert Downey Jr., Chris Evans, Chris Hemsworth, Pedro Pascal, "
            "Paul Rudd, Anthony Mackie, Florence Pugh, Vanessa Kirby, "
            "Ebon Moss-Bachrach, Wyatt Russell, Channing Tatum"
        )
        result["plot"] = "Heroes from three worlds join forces to face Doctor Doom."
    if row["id"] == "tt37524290":
        result.update(
            runtime=170,
            certificate="UA16+",
            director="Karthik Varma Dandu",
            actors="Naga Chaitanya Akkineni, Meenakshi Chaudhary, Sparsh Shrivastava",
        )
    overrides = json.loads((ROOT / "movie_artwork.json").read_text())
    for field, value in overrides.get(row["id"], {}).items():
        if value is None:
            result.pop(field, None)
        else:
            result[field] = value
    return result


def refresh_editorial_details(session: Session):
    """Apply verified metadata without writing screening or inventory records."""
    serialize(session)
    for row in releases():
        movie = session.get(Movie, row["id"])
        if movie:
            movie.details = localize(movie.details)
            if row["trailer"]:
                movie.trailer = row["trailer"]
    session.commit()


def season(session: Session):
    serialize(session)
    for row in releases():
        movie = session.get(Movie, row["id"])
        if movie:
            if not movie.details.get("india") and not movie.trailer:
                movie.trailer = row["trailer"] or None
            movie.details = localize(movie.details)
        else:
            session.add(
                Movie(
                    id=row["id"],
                    details=localize({"id": row["id"]}),
                    trailer=row["trailer"] or None,
                )
            )
    regions = json.loads((ROOT / "bengaluru.json").read_text())
    import_cinemas(session, regions)
    serialize(session)
    for i, venue in enumerate(providers.cinemas("Bengaluru", regions["Bengaluru"])):
        rows, blocks = [(5, [4, 5]), (8, [5, 5]), (9, [3, 7, 3])][i % 3]
        session.execute(
            insert(Screen)
            .values(
                id=uuid5(NAMESPACE_URL, venue["id"] + ":2"),
                cinema_id=venue["id"],
                name="Screen 2",
                rows=rows,
                blocks=blocks,
            )
            .on_conflict_do_nothing()
        )
    session.commit()


def generate_city(
    session: Session,
    now: datetime,
    movies: list[Movie],
    deadline: datetime | None = None,
):
    screens = session.scalars(
        select(Screen)
        .join(Cinema)
        .where(Cinema.city == "Bengaluru", Cinema.active, Screen.active)
        .order_by(Screen.cinema_id, Screen.name)
        .limit(48)
    ).all()
    if not screens:
        conflict("Import Bengaluru cinemas first.")
    count = 0
    for i, screen in enumerate(screens):
        if deadline is not None and datetime.now(UTC) >= deadline:
            break
        serialize(session)
        taken = set(
            session.scalars(
                select(Screening.occurrence).where(
                    Screening.screen_id == screen.id, Screening.occurrence.is_not(None)
                )
            )
        )
        existing_slots = [
            (start, duration)
            for start, duration in session.execute(
                select(Event.starts_at, Screening.duration)
                .join(Screening, Screening.event_id == Event.id)
                .where(Screening.screen_id == screen.id, Event.archived_at.is_(None))
            )
        ]
        for day in range(8):
            if deadline is not None and datetime.now(UTC) >= deadline:
                break
            for slot, hour in enumerate([9, 13, 18, 22]):
                if deadline is not None and datetime.now(UTC) >= deadline:
                    break
                start = now.replace(
                    hour=hour, minute=30 * (slot % 2), second=0, microsecond=0
                ) + timedelta(days=day)
                key = f"{screen.id}:{start.isoformat()}"
                if key in taken or not now < start <= now + timedelta(days=7):
                    continue
                eligible = [m for m in movies if m.details["india"] <= start.date().isoformat()]
                if not eligible:
                    continue
                m = eligible[(i + slot // 2 + start.toordinal()) % len(eligible)]
                langs = m.details["language"].split(", ")
                if schedule(
                    session,
                    screen,
                    m,
                    start,
                    Decimal(150 + slot * 45 + i % 4 * 25),
                    langs[i % len(langs)],
                    "2D",
                    key,
                    existing_slots,
                ):
                    count += 1
        session.commit()
        print(f"Screen {i + 1}/{len(screens)} committed ({count} screenings created)", flush=True)
    serialize(session)
    community(session, now, True)
    session.commit()
    return count
