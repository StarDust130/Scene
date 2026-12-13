from datetime import datetime
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.orm import Session

from .db.booking import Booking
from .db.event import Event
from .inventory import database_now, lock_event


def create_booking(
    session: Session, event_id: UUID, user_id: UUID, tickets: int
) -> tuple[Booking, Event, datetime]:
    event = lock_event(session, event_id)
    now = database_now(session)
    if event.starts_at <= now:
        raise HTTPException(409, "This event has already started.")
    if tickets > event.available_seats:
        raise HTTPException(409, "There are not enough seats available.")
    booking = Booking(
        user_id=user_id,
        event_id=event.id,
        tickets=tickets,
        unit_price=event.ticket_price,
        total_price=event.ticket_price * tickets,
        booked_at=now,
        status="confirmed",
    )
    event.available_seats -= tickets
    session.flush()
    session.add(booking)
    session.flush()
    session.commit()
    return booking, event, now
