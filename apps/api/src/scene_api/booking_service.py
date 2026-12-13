from datetime import datetime
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db.booking import Booking
from .db.event import Event
from .db.user import User
from .inventory import database_now, lock_event


def create_booking(
    session: Session, event_id: UUID, user_id: UUID, tickets: int, key: str | None = None
) -> tuple[Booking, Event, datetime]:
    if key is not None:
        session.execute(select(User.id).where(User.id == user_id).with_for_update(key_share=True))
        original = session.scalar(
            select(Booking)
            .where(
                Booking.user_id == user_id,
                Booking.idempotency_key == key,
            )
            .execution_options(populate_existing=True)
        )
        if original is not None:
            if original.event_id != event_id or original.tickets != tickets:
                raise HTTPException(409, "This booking key was used for a different request.")
            event = session.get_one(Event, original.event_id)
            return original, event, database_now(session)

    event = lock_event(session, event_id)
    now = database_now(session)
    if event.starts_at <= now:
        raise HTTPException(409, "This event has already started.")
    if tickets > event.available_seats:
        raise HTTPException(409, "There are not enough seats available.")
    booking = Booking(
        user_id=user_id,
        idempotency_key=key,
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


def cancel_booking(
    session: Session, booking_id: UUID, user_id: UUID
) -> tuple[Booking, Event, datetime]:
    owned = (Booking.id == booking_id, Booking.user_id == user_id)
    event_id = session.scalar(select(Booking.event_id).where(*owned))
    if event_id is None:
        raise HTTPException(404, "Booking not found.")
    event = lock_event(session, event_id, include_archived=True)
    booking = session.scalar(
        select(Booking).where(*owned).with_for_update().execution_options(populate_existing=True)
    )
    if booking is None:
        raise HTTPException(404, "Booking not found.")
    if booking.status == "cancelled":
        raise HTTPException(409, "This booking is already cancelled.")
    now = database_now(session)
    if event.starts_at <= now:
        raise HTTPException(409, "This event has already started.")
    event.available_seats += booking.tickets
    session.flush()
    booking.status = "cancelled"
    booking.cancelled_at = now
    session.flush()
    session.commit()
    return booking, event, now
