from datetime import datetime, timedelta
from decimal import Decimal
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import seats
from .config import Settings, get_settings
from .db.booking import Booking
from .db.event import Event
from .db.seat import Allocation
from .db.user import User
from .demo_inventory import release_expired
from .inventory import database_now, lock_event


def create_booking(
    session: Session,
    event_id: UUID,
    user_id: UUID,
    tickets: int,
    key: str | None = None,
    settings: Settings | None = None,
    seat_ids: list[UUID] | None = None,
    expected_price: Decimal | None = None,
) -> tuple[Booking, Event, datetime]:
    if seat_ids is not None and (len(seat_ids) != tickets or len(set(seat_ids)) != tickets):
        raise HTTPException(422, "Choose one unique seat for each ticket.")
    user = session.get_one(User, user_id)
    if key is not None or user.is_demo:
        session.execute(select(User.id).where(User.id == user_id).with_for_update(key_share=True))
    if key is not None:
        original = session.scalar(
            select(Booking)
            .where(
                Booking.user_id == user_id,
                Booking.idempotency_key == key,
            )
            .execution_options(populate_existing=True)
        )
        if original is not None:
            if (
                original.event_id != event_id
                or original.tickets != tickets
                or original.explicit_seats != (seat_ids is not None)
                or (
                    seat_ids is not None
                    and set(seat_ids)
                    != set(
                        session.scalars(
                            select(Allocation.seat_id).where(Allocation.booking_id == original.id)
                        )
                    )
                )
            ):
                raise HTTPException(409, "This booking key was used for a different request.")
            event = lock_event(session, original.event_id, include_archived=True)
            session.refresh(original)
            return original, event, database_now(session)

    event = lock_event(session, event_id)
    now = database_now(session)
    if event.starts_at <= now:
        raise HTTPException(409, "This event has already started.")
    release_expired(session, event, now)
    expiry = None
    if user.is_demo:
        settings = settings or get_settings()
        active = select(func.coalesce(func.sum(Booking.tickets), 0)).where(
            Booking.status == "confirmed",
            Booking.expires_at > now,
        )
        user_tickets = session.execute(active.where(Booking.user_id == user_id)).scalar_one()
        event_tickets = session.execute(active.where(Booking.event_id == event.id)).scalar_one()
        budget = min(
            settings.demo_max_active_tickets_per_event,
            event.capacity * settings.demo_max_event_inventory_percent // 100,
        )
        if (
            tickets > settings.demo_max_tickets_per_booking
            or user_tickets + tickets > settings.demo_max_active_tickets_per_user
            or event_tickets + tickets > budget
            or tickets >= event.available_seats
        ):
            raise HTTPException(409, "This request exceeds the demo reservation limits.")
        expiry = now + timedelta(minutes=settings.demo_booking_ttl_minutes)
    if tickets > event.available_seats:
        raise HTTPException(409, "There are not enough seats available.")
    if expected_price is not None and expected_price != event.ticket_price:
        raise HTTPException(409, "Ticket price changed. Review the new total before confirming.")
    chosen = seats.choose(session, event.id, tickets, seat_ids)
    booking = Booking(
        explicit_seats=seat_ids is not None,
        user_id=user_id,
        idempotency_key=key,
        expires_at=expiry,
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
    session.add_all(Allocation(booking_id=booking.id, event_id=event.id, seat_id=s) for s in chosen)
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
    seats.release(session, [booking.id], now)
    booking.status = "cancelled"
    booking.cancelled_at = now
    booking.cancellation_reason = (
        "demo_expired" if booking.expires_at is not None and booking.expires_at <= now else "user"
    )
    session.flush()
    session.commit()
    return booking, event, now
