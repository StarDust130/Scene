from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from psycopg.errors import UniqueViolation
from pydantic import HttpUrl
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from ..db.event import Event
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


def find_event(session: Database, event_id: UUID, *, lock: bool = False) -> Event:
    query = select(Event).where(Event.id == event_id, Event.archived_at.is_(None))
    event = session.scalar(query.with_for_update() if lock else query)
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



@router.post("", status_code=201, dependencies=[Admin])
def create_event(payload: EventCreate, session: Database) -> EventView:
    event = Event(**values(payload), available_seats=payload.capacity)
    session.add(event)
    persist(session)
    return EventView.model_validate(event)
