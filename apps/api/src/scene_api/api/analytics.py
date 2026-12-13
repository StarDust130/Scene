"""Admin-only aggregate reporting without customer identifiers."""

from typing import Annotated

from fastapi import Query
from sqlalchemy import text

from .auth import Database

REPORT = text("""
WITH period AS (
    SELECT b.*, e.name, e.category, s.movie_id, u.is_demo,
           (b.booked_at AT TIME ZONE 'Asia/Kolkata')::date AS day
    FROM bookings b JOIN events e ON e.id=b.event_id
    JOIN users u ON u.id=b.user_id
    LEFT JOIN screenings s ON s.event_id=e.id
    WHERE b.booked_at >= transaction_timestamp() - :days * interval '1 day'
), confirmed AS (
    SELECT * FROM period WHERE status='confirmed'
), daily AS (
    SELECT day, count(*) AS bookings, sum(tickets) AS tickets,
           count(*) FILTER (WHERE is_demo) AS demo
    FROM confirmed GROUP BY day ORDER BY day
), categories AS (
    SELECT category AS label, sum(tickets) AS tickets FROM confirmed
    GROUP BY category ORDER BY tickets DESC, label
), movies_rank AS (
    SELECT movie_id AS id, min(name) AS label, sum(tickets) AS tickets
    FROM confirmed WHERE movie_id IS NOT NULL
    GROUP BY movie_id ORDER BY tickets DESC, label, id LIMIT 8
), recent AS (
    SELECT name, status, tickets, total_price::text AS value, booked_at, is_demo
    FROM period ORDER BY booked_at DESC, id DESC LIMIT 10
), upcoming AS (
    SELECT e.*, s.event_id IS NOT NULL AS screening
    FROM events e LEFT JOIN screenings s ON s.event_id=e.id
    WHERE e.archived_at IS NULL AND e.starts_at > transaction_timestamp()
), inventory AS (
    SELECT count(*) FILTER (WHERE NOT screening) AS events,
           (SELECT count(*) FROM cinemas WHERE active) AS cinemas,
           count(*) FILTER (WHERE screening) AS screenings,
           coalesce(sum(capacity),0) AS capacity,
           coalesce(sum(available_seats),0) AS available,
           (SELECT count(*) FROM screening_seats s JOIN upcoming u ON s.event_id=u.id
            WHERE s.blocked) AS blocked
    FROM upcoming
)
SELECT json_build_object(
    'today', (transaction_timestamp() AT TIME ZONE 'Asia/Kolkata')::date,
    'totals', (SELECT json_build_object(
        'confirmed', count(*), 'tickets', coalesce(sum(tickets),0),
        'cancelled', (SELECT count(*) FROM period WHERE status='cancelled'),
        'value', coalesce(sum(total_price),0)::text) FROM confirmed),
    'demo', (SELECT json_build_object('bookings', count(*), 'tickets', coalesce(sum(tickets),0),
        'value', coalesce(sum(total_price),0)::text) FROM confirmed WHERE is_demo),
    'inventory', (SELECT row_to_json(inventory) FROM inventory),
    'activity', coalesce((SELECT json_agg(daily ORDER BY day) FROM daily),'[]'::json),
    'categories', coalesce((SELECT json_agg(categories ORDER BY tickets DESC, label)
        FROM categories),'[]'::json),
    'movies', coalesce((SELECT json_agg(movies_rank ORDER BY tickets DESC, label, id)
        FROM movies_rank),'[]'::json),
    'recent', coalesce((SELECT json_agg(recent ORDER BY booked_at DESC) FROM recent),'[]'::json)
)
""")


def analytics(
    session: Database,
    days: Annotated[int, Query(ge=1, le=90)] = 30,
):
    return session.execute(REPORT, {"days": days}).scalar_one()
