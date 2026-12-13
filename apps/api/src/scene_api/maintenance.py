"""Idempotent production bootstrap and rolling maintenance commands."""

import argparse
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from . import auth_limits, demo_inventory
from .catalogue import generate, season
from .config import get_settings
from .db.engine import create_db_engine
from .seed_events import seed


def bootstrap(session: Session) -> dict[str, int]:
    """Create a complete catalogue when needed and repair a partial one."""
    seeded = seed(session)
    season(session)
    created = generate(session, deadline=datetime.now(UTC) + timedelta(minutes=3))
    released = demo_inventory.cleanup(session)
    counters = auth_limits.cleanup(session)
    summary = {
        "seeded_events": seeded,
        "created_screenings": created,
        "released_demo_seats": released,
        "removed_auth_counters": counters,
    }
    print(f"Catalogue bootstrap complete: {summary}", flush=True)
    return summary


def maintain(session: Session) -> dict[str, int]:
    """Top up the rolling schedule and release abandoned reservations."""
    created = generate(session, deadline=datetime.now(UTC) + timedelta(minutes=8))
    released = demo_inventory.cleanup(session)
    counters = auth_limits.cleanup(session)
    summary = {
        "created_screenings": created,
        "released_demo_seats": released,
        "removed_auth_counters": counters,
    }
    print(f"Catalogue maintenance complete: {summary}", flush=True)
    return summary


def cleanup(session: Session) -> dict[str, int]:
    released = demo_inventory.cleanup(session)
    counters = auth_limits.cleanup(session)
    summary = {"released_demo_seats": released, "removed_auth_counters": counters}
    print(f"Reservation cleanup complete: {summary}", flush=True)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Bootstrap or maintain the Scene catalogue.")
    parser.add_argument(
        "action", nargs="?", choices=["bootstrap", "maintain", "cleanup"], default="maintain"
    )
    args = parser.parse_args()
    engine = create_db_engine(get_settings().effective_database_url)
    try:
        with Session(engine) as session:
            match args.action:
                case "bootstrap":
                    bootstrap(session)
                case "cleanup":
                    cleanup(session)
                case _:
                    maintain(session)
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
