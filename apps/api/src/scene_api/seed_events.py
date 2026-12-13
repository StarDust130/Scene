"""Insert the simulated Scene catalogue into the configured database."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from .config import get_settings
from .db.engine import create_db_engine
from .db.event import Event

EVENTS = (
    (
        "Bengaluru",
        "movie",
        "The Midnight Archive",
        "Orchid Cinema",
        "A fictional late-night mystery screening with an introduction.",
        "350.00",
        120,
    ),
    (
        "Mumbai",
        "concert",
        "Harbour Frequencies",
        "Breakwater Hall",
        "An evening of indie electronic sets and live percussion.",
        "975.00",
        600,
    ),
    (
        "Delhi",
        "comedy",
        "After Hours Stand-up",
        "Lantern Room",
        "A rotating lineup of fictional comics with new short sets.",
        "499.00",
        95,
    ),
    (
        "Hyderabad",
        "sports",
        "Deccan Arena Final",
        "Copperfield Arena",
        "A simulated indoor football final between two local clubs.",
        "250.00",
        1400,
    ),
    (
        "Pune",
        "conference",
        "Future of the City",
        "Canopy Centre",
        "Lightning talks and workshops on how neighbourhoods change.",
        "1250.00",
        240,
    ),
    (
        "Chennai",
        "theatre",
        "Letters from the Coast",
        "Tidewell Theatre",
        "An intimate play about two siblings returning to their seaside hometown.",
        "600.00",
        180,
    ),
)


def seed(session: Session, *, now: datetime | None = None) -> int:
    current = (now or datetime.now(UTC)).astimezone(ZoneInfo("Asia/Kolkata"))
    evening = current.replace(hour=19, minute=0, second=0, microsecond=0)
    starts = [
        evening + timedelta(days=(weekday - evening.weekday()) % 7)
        for weekday in range(len(EVENTS))
    ]
    starts = [start if start > current else start + timedelta(days=7) for start in starts]
    rows = [
        {
            "code": f"DEMO-{category.upper()}-{start:%Y%m%d}",
            "city": city,
            "category": category,
            "name": name,
            "venue": venue,
            "description": description,
            "ticket_price": Decimal(price),
            "starts_at": start.astimezone(UTC),
            "capacity": capacity,
            "available_seats": capacity,
            "is_simulated": True,
        }
        for start, (city, category, name, venue, description, price, capacity) in zip(
            starts, EVENTS, strict=True
        )
    ]
    inserted = session.scalars(
        insert(Event)
        .values(rows)
        .on_conflict_do_nothing(index_elements=[Event.code])
        .returning(Event.id)
    ).all()
    session.commit()
    return len(inserted)


def main() -> None:
    engine = create_db_engine(get_settings().effective_database_url)
    try:
        with Session(engine) as session:
            print(f"Inserted {seed(session)} simulated events.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
