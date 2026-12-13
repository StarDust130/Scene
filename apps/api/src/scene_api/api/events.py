from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from psycopg.errors import UniqueViolation
from pydantic import HttpUrl
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from ..db.cinema import Movie, Screening
from ..db.event import Event
from ..inventory import database_now, has_confirmed_bookings, lock_event
from ..seats import auditorium
from .auth import AuthenticatedUser, Database, require_admin
from .event_schemas import (
    MAX_CAPACITY,
    EventCreate,
    EventPage,
    EventSearch,
    EventUpdate,
    EventView,
    Pagination,
    SeatAddition,
)

router = APIRouter(prefix="/api/events", tags=["events"])
Admin = Depends(require_admin)


def persist(session: Database) -> None:
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        if (
            isinstance(exc.orig, UniqueViolation)
            and exc.orig.diag.constraint_name == "uq_events_code"
        ):
            raise HTTPException(409, "Event code already exists.") from None
        raise


def values(payload: EventCreate | EventUpdate) -> dict[str, object]:
    return {
        key: str(value) if isinstance(value, HttpUrl) else value
        for key, value in payload.model_dump(exclude_unset=True).items()
    }


def find_event(session: Database, event_id: UUID) -> Event:
    query = select(Event).where(Event.id == event_id, Event.archived_at.is_(None))
    event = session.scalar(query)
    if event is None:
        raise HTTPException(404, "Event not found.")
    return event


def page(session: Database, user: AuthenticatedUser, filters: Pagination) -> EventPage:
    query = select(Event).where(Event.archived_at.is_(None))
    if filters.include_past:
        if user.role != "admin":
            raise HTTPException(403, "Administrator access is required.")
    else:
        query = query.where(Event.starts_at > datetime.now(UTC))
    if isinstance(filters, EventSearch):
        if filters.availability == "past":
            query = query.where(Event.starts_at <= datetime.now(UTC))
        elif filters.availability:
            query = query.where(
                Event.starts_at > datetime.now(UTC),
                Event.available_seats == 0
                if filters.availability == "sold"
                else Event.available_seats > 0,
            )
        if filters.exclude_screenings:
            query = query.where(
                ~select(Screening.event_id).where(Screening.event_id == Event.id).exists()
            )
        for column, value in (
            (Event.name, filters.name),
            (Event.venue, filters.venue),
            (Event.city, filters.city),
        ):
            if value is not None:
                query = query.where(func.lower(column).contains(value.lower(), autoescape=True))
        if filters.category is not None:
            query = query.where(Event.category == filters.category)
        if filters.from_date is not None:
            query = query.where(Event.starts_at >= filters.from_date)
        if filters.to_date is not None:
            query = query.where(Event.starts_at <= filters.to_date)
        if filters.min_price is not None:
            query = query.where(Event.ticket_price >= filters.min_price)
        if filters.max_price is not None:
            query = query.where(Event.ticket_price <= filters.max_price)
    total = session.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = session.scalars(
        query.order_by(Event.starts_at, Event.code).offset(filters.offset).limit(filters.limit)
    )
    return EventPage(
        items=[EventView.model_validate(event) for event in rows],
        total=total,
        offset=filters.offset,
        limit=filters.limit,
    )


@router.get("")
def list_events(
    session: Database, user: AuthenticatedUser, filters: Annotated[Pagination, Query()]
) -> EventPage:
    return page(session, user, filters)


@router.get("/search")
def search_events(
    session: Database, user: AuthenticatedUser, filters: Annotated[EventSearch, Query()]
) -> EventPage:
    return page(session, user, filters)


@router.get("/{event_id}")
def event_details(event_id: UUID, session: Database, user: AuthenticatedUser) -> EventView:
    event = find_event(session, event_id)
    if user.role != "admin" and event.starts_at <= datetime.now(UTC):
        raise HTTPException(404, "Event not found.")
    view = EventView.model_validate(event)
    view.seating = auditorium(session, event_id)
    if view.seating:
        movie = session.get_one(Movie, view.seating.movie_id)
        view.poster_url = movie.details.get("poster")
        view.available_seats = sum(not seat.booked for seat in view.seating.seats)
    return view


@router.post("", status_code=201, dependencies=[Admin])
def create_event(payload: EventCreate, session: Database) -> EventView:
    event = Event(**values(payload), available_seats=payload.capacity)
    session.add(event)
    persist(session)
    return EventView.model_validate(event)


@router.put("/{event_id}", dependencies=[Admin])
def update_event(event_id: UUID, payload: EventUpdate, session: Database) -> EventView:
    event = lock_event(session, event_id)
    if session.get(Screening, event_id) and payload.model_fields_set - {"ticket_price"}:
        raise HTTPException(409, "Only price can change. Archive and replace the screening.")
    if payload.starts_at is not None and payload.starts_at != event.starts_at:
        if payload.starts_at <= database_now(session):
            raise HTTPException(422, "Start time must be in the future.")
        if has_confirmed_bookings(session, event.id):
            raise HTTPException(409, "Cannot reschedule an event with confirmed bookings.")
    for field, value in values(payload).items():
        setattr(event, field, value)
    persist(session)
    return EventView.model_validate(event)


@router.delete("/{event_id}", status_code=204, dependencies=[Admin])
def archive_event(event_id: UUID, session: Database) -> None:
    event = lock_event(session, event_id)
    now = database_now(session)
    if event.starts_at > now and has_confirmed_bookings(session, event.id):
        raise HTTPException(409, "Cannot archive an upcoming event with confirmed bookings.")
    event.archived_at = now
    persist(session)


@router.post("/{event_id}/add-seats", dependencies=[Admin])
def add_seats(event_id: UUID, payload: SeatAddition, session: Database) -> EventView:
    event = lock_event(session, event_id)
    if session.get(Screening, event_id):
        raise HTTPException(409, "Use a new screening with an updated screen layout.")
    if event.capacity + payload.seats > MAX_CAPACITY:
        raise HTTPException(422, "Event capacity would exceed 1000000.")
    event.capacity += payload.seats
    event.available_seats += payload.seats
    persist(session)
    return EventView.model_validate(event)
