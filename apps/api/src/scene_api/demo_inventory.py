"""Release expired reservations while holding the event lock."""

from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from .config import get_settings
from .db.booking import Booking
from .db.engine import create_db_engine
from .db.event import Event
from .inventory import database_now, lock_event
from .seats import release


def release_expired(session: Session, event: Event, now: datetime) -> int:
    if event.starts_at <= now:
        return 0
    tickets = session.execute(
        update(Booking)
        .where(
            Booking.event_id == event.id, Booking.status == "confirmed", Booking.expires_at <= now
        )
        .values(status="cancelled", cancelled_at=now, cancellation_reason="demo_expired")
        .returning(Booking.id, Booking.tickets)
    ).all()
    release(session, [id for id, _ in tickets], now)
    released = sum(n for _, n in tickets)
    event.available_seats += released
    return released


def cleanup(session: Session) -> int:
    events = session.scalars(
        select(Booking.event_id)
        .join(Event, Event.id == Booking.event_id)
        .where(
            Booking.status == "confirmed",
            Booking.expires_at <= database_now(session),
            Event.starts_at > database_now(session),
        )
        .distinct()
        .order_by(Booking.event_id)
    ).all()
    session.commit()
    released = 0
    for event_id in events:
        event = lock_event(session, event_id, include_archived=True)
        released += release_expired(session, event, database_now(session))
        session.commit()
    return released


def main() -> None:
    engine = create_db_engine(get_settings().effective_database_url)
    try:
        with Session(engine) as session:
            print(f"Released {cleanup(session)} demo seats.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
