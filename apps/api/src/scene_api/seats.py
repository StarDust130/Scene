"""The event row serializes allocation and release. A partial index guards active seats."""

from datetime import datetime
from uuid import UUID, uuid4

from fastapi import HTTPException
from pydantic import BaseModel
from sqlalchemy import insert, select, update
from sqlalchemy.orm import Session

from .db.cinema import Movie, Screen, Screening
from .db.seat import Allocation, Seat


class SeatView(BaseModel):
    id: UUID
    row: str
    number: int
    block: int
    label: str
    booked: bool


class Auditorium(BaseModel):
    screen: str
    language: str
    presentation: str
    movie_id: str
    seats: list[SeatView]


def build(session: Session, show: Screening, unavailable: int = 0):
    items = []
    for r in range(show.rows):
        number = 0
        for index, count in enumerate(show.blocks):
            for _ in range(count):
                number += 1
                items.append(
                    dict(
                        id=uuid4(),
                        event_id=show.event_id,
                        row_name=chr(65 + r),
                        number=number,
                        block=index,
                    )
                )
    if unavailable:
        # Keep front-row groups together. Scatter closures elsewhere reproducibly.
        from random import Random

        for item in items:
            item["blocked"] = False
        for item in Random(show.event_id.int).sample(items[6:], unavailable):
            item["blocked"] = True
    session.execute(insert(Seat), items)


def layout(session: Session, event_id: UUID):
    booked = (
        select(Allocation.seat_id)
        .where(Allocation.seat_id == Seat.id, Allocation.released_at.is_(None))
        .exists()
    )
    return session.execute(
        select(Seat, booked | Seat.blocked)
        .where(Seat.event_id == event_id)
        .order_by(Seat.row_name, Seat.number)
    ).all()


def auditorium(session: Session, event_id: UUID) -> Auditorium | None:
    show = session.get(Screening, event_id)
    if not show:
        return None
    return Auditorium(
        screen=session.get_one(Screen, show.screen_id).name,
        movie_id=show.movie_id,
        language=show.language,
        presentation=show.presentation,
        seats=[
            SeatView(
                id=s.id, row=s.row_name, number=s.number, label=s.label, block=s.block, booked=taken
            )
            for s, taken in layout(session, event_id)
        ],
    )


def choose(
    session: Session, event_id: UUID, tickets: int, requested: list[UUID] | None
) -> list[UUID]:
    if not session.get(Screening, event_id):
        if requested is not None:
            raise HTTPException(422, "This event uses quantity booking.")
        return []
    available = [s for s, taken in layout(session, event_id) if not taken]
    if requested is not None:
        if set(requested).difference(s.id for s in available):
            raise HTTPException(409, "Some seats are no longer available. Review your selection.")
        return requested
    run: list[Seat] = []
    for seat in available:
        if run and (
            seat.row_name != run[-1].row_name
            or seat.block != run[-1].block
            or seat.number != run[-1].number + 1
        ):
            run.clear()
        run.append(seat)
        if len(run) == tickets:
            return [s.id for s in run]
    if len(available) < tickets:
        raise HTTPException(409, "There are not enough seats available.")
    return [s.id for s in available[:tickets]]


def release(session: Session, booking_ids: list[UUID], now: datetime):
    if booking_ids:
        session.execute(
            update(Allocation)
            .where(Allocation.booking_id.in_(booking_ids), Allocation.released_at.is_(None))
            .values(released_at=now)
        )


class TicketSeats(BaseModel):
    seat_ids: list[UUID] = []
    seat_labels: list[str] = []
    screen: str | None = None
    poster_url: str | None = None


def history_seats(session: Session, ids: list[UUID]) -> dict[UUID, TicketSeats]:
    result: dict[UUID, TicketSeats] = {}
    rows = session.execute(
        select(Allocation.booking_id, Seat, Screen.name, Movie.details["poster"].astext)
        .select_from(Allocation)
        .join(Seat, Seat.id == Allocation.seat_id)
        .join(Screening, Screening.event_id == Seat.event_id)
        .join(Screen, Screen.id == Screening.screen_id)
        .join(Movie, Movie.id == Screening.movie_id)
        .where(Allocation.booking_id.in_(ids))
        .order_by(Seat.row_name, Seat.number)
    )
    for booking_id, seat, screen, poster in rows:
        if booking_id not in result:
            result[booking_id] = TicketSeats(screen=screen, poster_url=poster)
        result[booking_id].seat_ids.append(seat.id)
        result[booking_id].seat_labels.append(seat.label)
    return result
