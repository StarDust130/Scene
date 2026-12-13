from typing import Annotated, Any, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, Field, StrictInt, StringConstraints
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from .. import catalogue as cat
from ..db.booking import Booking
from ..db.cinema import Cinema, Movie, Screen, Screening
from ..db.event import Event
from ..inventory import database_now
from ..providers import ProviderError
from .analytics import analytics
from .auth import AuthenticatedUser, Database, require_admin
from .event_schemas import Money, StartTime, Title

router = APIRouter(prefix="/api/cinema")
admin = APIRouter(dependencies=[Depends(require_admin)])


@router.get("")
def browse(
    session: Database,
    user: AuthenticatedUser,
    city: str = "",
    discovery: bool = False,
    region_only: bool = False,
) -> dict[str, Any]:
    films = select(Movie)
    if (discovery or user.role != "admin") and session.scalar(
        select(Movie.id).where(Movie.details["india"].astext.is_not(None))
    ):
        city = "Bengaluru"
        films = films.where(Movie.details["india"].astext.is_not(None))
    if region_only:
        return {"region": city}
    reserved = {}
    if user.role == "admin" and not discovery:
        reserved = dict(
            session.execute(
                select(Booking.event_id, func.sum(Booking.tickets))
                .join(Screening, Screening.event_id == Booking.event_id)
                .where(Booking.status == "confirmed")
                .group_by(Booking.event_id)
            ).all()
        )
    venues = select(Cinema)
    screens = select(Screen).join(Cinema)
    shows = (
        select(
            Event.id,
            Event.name,
            Event.city,
            Event.venue,
            Event.starts_at,
            Event.ticket_price,
            Event.available_seats,
            Event.capacity,
            Screening.screen_id,
            Screening.duration,
            Screening.movie_id,
            Screening.language,
            Screening.presentation,
            Screen.name,
        )
        .join(Screening, Screening.event_id == Event.id)
        .join(Screen, Screen.id == Screening.screen_id)
        .where(
            Screening.movie_id.in_(films.with_only_columns(Movie.id)),
            Event.archived_at.is_(None),
            Event.starts_at > database_now(session),
        )
        .order_by(Event.starts_at, Event.id)
    )
    if city:
        venues = venues.where(Cinema.city == city)
        screens = screens.where(Cinema.city == city)
        shows = shows.where(Event.city == city)
    if user.role != "admin":
        venues = venues.where(Cinema.active)
        screens = screens.where(Screen.active, Cinema.active)
    return {
        "movies": [
            {
                **m.details,
                "trailer": m.trailer,
                "source": "OMDb" if m.synced_at else "Scene",
                "synced_at": m.synced_at,
            }
            for m in session.scalars(
                films.order_by(Movie.details["india"].astext.desc().nullslast(), Movie.id)
            )
        ],
        "cinemas": jsonable_encoder(list(session.scalars(venues.order_by(Cinema.name)))),
        "screens": jsonable_encoder(list(session.scalars(screens.order_by(Screen.name)))),
        "shows": [
            dict(
                id=event_id,
                name=name,
                city=city,
                venue=venue,
                screen=screen,
                screen_id=screen_id,
                duration=duration,
                movie_id=movie_id,
                language=language,
                presentation=presentation,
                starts_at=starts_at,
                ticket_price=str(ticket_price),
                available_seats=available_seats,
                capacity=capacity,
                reserved=(
                    reserved.get(event_id, 0) if user.role == "admin" and not discovery else None
                ),
            )
            for (
                event_id,
                name,
                city,
                venue,
                starts_at,
                ticket_price,
                available_seats,
                capacity,
                screen_id,
                duration,
                movie_id,
                language,
                presentation,
                screen,
            ) in session.execute(shows)
        ],
    }


@admin.get("/overview")
def overview(session: Database):
    upcoming = (
        select(Event)
        .where(Event.archived_at.is_(None), Event.starts_at > database_now(session))
        .subquery()
    )
    return {
        "Upcoming events": session.scalar(
            select(func.count())
            .select_from(upcoming)
            .where(~upcoming.c.id.in_(select(Screening.event_id)))
        ),
        "Imported movies": session.scalar(select(func.count(Movie.id))),
        "Active cinemas": session.scalar(select(func.count(Cinema.id)).where(Cinema.active)),
        "Upcoming screenings": session.scalar(
            select(func.count(Screening.event_id)).join(
                upcoming, upcoming.c.id == Screening.event_id
            )
        ),
        "Available seats": session.scalar(select(func.sum(upcoming.c.available_seats))) or 0,
    }


@admin.post("/season")
def season(session: Database):
    cat.season(session)
    return {"done": True}


@admin.post("/fixtures")
def fixtures(session: Database):
    cat.fixtures(session)
    return {"done": True}


@admin.post("/generate")
def generate(session: Database):
    return {"created": cat.generate(session)}


class Lookup(BaseModel):
    query: Title
    refresh: bool = False


@admin.post("/preview")
@admin.post("/import")
def movie(session: Database, request: Request, payload: Lookup):
    try:
        return cat.fetch_movie(
            session,
            request.app.state.settings,
            payload.query,
            request.url.path.endswith("/import"),
            payload.refresh,
        )
    except ProviderError as exc:
        raise HTTPException(503, str(exc)) from None


class Trailer(BaseModel):
    id: str
    trailer: Annotated[str, Field(pattern=r"^[a-zA-Z0-9_-]{11}$")] | None


@admin.post("/trailer")
def trailer(session: Database, payload: Trailer):
    film = session.get(Movie, payload.id)
    if not film:
        raise HTTPException(404, "Movie not found.")
    film.trailer = payload.trailer
    session.commit()
    return {"done": True}


City = Literal["Bengaluru", "Delhi", "Mumbai"]


class VenueForm(BaseModel):
    id: str | None = None
    name: Title
    city: City
    address: Annotated[str, Field(max_length=240)] | None = None
    active: bool = True


class Layout(BaseModel):
    id: UUID | None = None
    cinema_id: str
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
    rows: Annotated[StrictInt, Field(ge=1, le=20)]
    blocks: Annotated[
        list[Annotated[StrictInt, Field(ge=1, le=12)]], Field(min_length=1, max_length=4)
    ]
    active: bool = True


def check_unused(session: Database, id: UUID | str):
    query = (
        select(Event.id)
        .join(Screening)
        .join(Screen)
        .where(
            Event.archived_at.is_(None),
            Event.starts_at > database_now(session),
        )
    )
    query = query.where(Screen.id == id if isinstance(id, UUID) else Screen.cinema_id == id)
    if session.scalar(query):
        cat.conflict("Archive upcoming screenings first.")


@admin.post("/cinemas")
def cinema(session: Database, payload: VenueForm):
    cat.serialize(session)
    if payload.id:
        venue = session.get(Cinema, payload.id)
        if not venue:
            raise HTTPException(404, "Cinema missing.")
        if not payload.active or venue.name != payload.name or venue.city != payload.city:
            check_unused(session, payload.id)
        if venue.source == "OpenStreetMap" and (venue.name, venue.city, venue.address) != (
            payload.name,
            payload.city,
            payload.address,
        ):
            cat.conflict("Imported location data is read-only.")
        venue.active = payload.active
        venue.name, venue.city, venue.address = payload.name, payload.city, payload.address
    else:
        venue = Cinema(id=str(uuid4()), source="Fictional", **payload.model_dump(exclude={"id"}))
        session.add(venue)
    session.commit()
    return {"id": venue.id}


@admin.post("/screens")
def screen(session: Database, payload: Layout):
    cat.serialize(session)
    if not session.get(Cinema, payload.cinema_id):
        raise HTTPException(404, "Cinema missing.")
    if payload.id:
        item = session.get(Screen, payload.id)
        if not item or item.cinema_id != payload.cinema_id:
            raise HTTPException(404, "Screen missing.")
        if item.name != payload.name:
            cat.conflict("Screen names are permanent. Create another screen.")
        if not payload.active:
            check_unused(session, item.id)
        item.rows, item.blocks, item.active = payload.rows, payload.blocks, payload.active
    else:
        item = Screen(**payload.model_dump(exclude={"id"}))
        session.add(item)
    try:
        session.commit()
    except IntegrityError:
        raise HTTPException(409, "Screen name already used.") from None
    return {"id": item.id}


class Showtime(BaseModel):
    movie_id: str
    screen_id: UUID
    starts_at: StartTime
    price: Money
    language: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)
    ] = "Original"
    presentation: Literal["2D", "3D"] = "2D"


@admin.post("/screenings")
def create(session: Database, payload: Showtime):
    cat.serialize(session)
    movie = session.get(Movie, payload.movie_id)
    screen = session.get(Screen, payload.screen_id)
    if not movie or not screen:
        raise HTTPException(404, "Movie or screen missing.")
    if payload.starts_at <= database_now(session):
        cat.conflict("Showtime must be in the future.")
    event = cat.schedule(
        session,
        screen,
        movie,
        payload.starts_at,
        payload.price,
        payload.language,
        payload.presentation,
    )
    assert event
    session.commit()
    return {"id": event.id}


admin.add_api_route("/analytics", analytics, methods=["GET"])
router.include_router(admin)
