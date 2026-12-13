from datetime import datetime
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import DateTime, func, select
from sqlalchemy.orm import Session

from .db.booking import Booking
from .db.event import Event


def database_now(session: Session) -> datetime:
    # Unlike now(), this reads PostgreSQL's current clock even after waiting on a lock.
    return session.execute(select(func.clock_timestamp(type_=DateTime(timezone=True)))).scalar_one()


def lock_event(session: Session, event_id: UUID, *, include_archived: bool = False) -> Event:
    query = select(Event).where(Event.id == event_id)
    if not include_archived:
        query = query.where(Event.archived_at.is_(None))
    event = session.scalar(query.with_for_update().execution_options(populate_existing=True))
    if event is None:
        raise HTTPException(404, "Event not found.")
    return event


def has_confirmed_bookings(session: Session, event_id: UUID) -> bool:
    return bool(
        session.scalar(
            select(
                select(Booking.id)
                .where(Booking.event_id == event_id, Booking.status == "confirmed")
                .exists()
            )
        )
    )
