from concurrent.futures import ThreadPoolExecutor
from time import monotonic, sleep
from uuid import uuid4

import pytest
from alembic import command
from postgres_schema import isolated_schema, migration_config
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError

from scene_api.config import Settings


def test_downgrade_rechecks_history_after_waiting_for_a_writer(test_settings: Settings) -> None:
    with isolated_schema(test_settings.effective_database_url) as url:
        options = str(url.query["options"]) + " -c lock_timeout=5000 -c statement_timeout=8000"
        config = migration_config(
            url.update_query_dict(
                {
                    "options": options,
                }
            )
        )
        command.upgrade(config, "0007_bookings")
        engine = create_engine(url)
        customer, event, booking = uuid4(), uuid4(), uuid4()
        try:
            with ThreadPoolExecutor(max_workers=1) as worker:
                with engine.begin() as writer:
                    writer.execute(
                        text("""
                        INSERT INTO users (id, name, email, password_hash)
                        VALUES (:customer, 'Fixture', 'migration@example.com', 'fixture')
                    """),
                        {"customer": customer},
                    )
                    writer.execute(
                        text("""
                        INSERT INTO events (id, code, name, description, venue, city, category,
                                            starts_at, ticket_price, capacity, available_seats)
                        VALUES (:event, 'MIGRATION', 'Fixture', 'Fixture', 'Fixture', 'Pune',
                                'concert', now() + interval '1 day', 1.00, 1, 0)
                    """),
                        {"event": event},
                    )
                    writer.execute(
                        text("""
                        INSERT INTO bookings (id, user_id, event_id, tickets, unit_price,
                                              total_price, booked_at, status)
                        VALUES (:booking, :customer, :event, 1, 1.00, 1.00, now(), 'confirmed')
                    """),
                        {"booking": booking, "customer": customer, "event": event},
                    )
                    blocker = writer.scalar(text("SELECT pg_backend_pid()"))
                    downgrade = worker.submit(command.downgrade, config, "0006_events")
                    deadline = monotonic() + 4
                    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as reader:
                        while not reader.scalar(
                            text("""
                            SELECT EXISTS (
                                SELECT FROM pg_stat_activity
                                WHERE :blocker = ANY(pg_blocking_pids(pid))
                            )
                        """),
                            {"blocker": blocker},
                        ):
                            assert not downgrade.done(), "Downgrade did not wait for the writer"
                            assert monotonic() < deadline, "Downgrade did not reach its table lock"
                            sleep(0.01)
                with pytest.raises(
                    DBAPIError, match="Cannot downgrade while booking history exists"
                ):
                    downgrade.result(timeout=10)
            with engine.connect() as conn:
                assert conn.scalar(text("SELECT count(*) FROM bookings")) == 1
                assert conn.scalar(text("SELECT available_seats FROM events")) == 0
                assert (
                    conn.scalar(text("SELECT version_num FROM alembic_version")) == "0007_bookings"
                )
        finally:
            engine.dispose()
