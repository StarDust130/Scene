from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Header, Query, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, select

from ..booking_service import cancel_booking, create_booking
from ..db.booking import Booking, BookingStatus
from ..db.event import Event
from ..inventory import database_now
from ..seats import TicketSeats, history_seats
from .auth import AuthenticatedUser, Database
from .event_schemas import Money, Seats, Timestamp

router = APIRouter(prefix="/api", tags=["bookings"])


class BookingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tickets: Seats
    seat_ids: list[UUID] | None = Field(default=None, min_length=1, max_length=960)
    expected_price: Money | None = None

    @field_validator("seat_ids", "expected_price")
    @classmethod
    def not_null(cls, value):
        if value is None:
            raise ValueError("Omit unused booking options.")
        return value


class BookingEvent(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    category: str
    venue: str
    city: str
    starts_at: Timestamp
    archived_at: Timestamp | None


class BookingView(TicketSeats):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    event_id: UUID
    tickets: int
    unit_price: Decimal
    total_price: Decimal
    booked_at: Timestamp
    status: BookingStatus
    cancelled_at: Timestamp | None
    expires_at: Timestamp | None
    cancellation_reason: str | None
    event: BookingEvent
    can_cancel: bool

    @classmethod
    def from_record(
        cls,
        session: Database,
        row: Booking,
        event: Event,
        now: datetime,
        extra: dict[UUID, TicketSeats] | None = None,
    ) -> "BookingView":
        if extra is None:
            extra = history_seats(session, [row.id])
        return cls(
            **extra.get(row.id, TicketSeats(poster_url=event.poster_url)).model_dump(),
            id=row.id,
            event_id=row.event_id,
            tickets=row.tickets,
            unit_price=row.unit_price,
            total_price=row.total_price,
            booked_at=row.booked_at,
            status=row.status,
            cancelled_at=row.cancelled_at,
            expires_at=row.expires_at,
            cancellation_reason=row.cancellation_reason,
            event=BookingEvent.model_validate(event),
            can_cancel=row.status == "confirmed" and event.starts_at > now,
        )


class HistoryPage(BaseModel):
    items: list[BookingView]
    total: int
    limit: int
    offset: int


@router.post("/events/{event_id}/book", status_code=201)
def book(
    event_id: UUID,
    payload: BookingRequest,
    request: Request,
    user: AuthenticatedUser,
    session: Database,
    idempotency_key: Annotated[str | None, Header(pattern=r"^[A-Za-z0-9_-]{1,128}$")] = None,
) -> BookingView:
    return BookingView.from_record(
        session,
        *create_booking(
            session,
            event_id,
            user.id,
            payload.tickets,
            idempotency_key,
            request.app.state.settings,
            payload.seat_ids,
            payload.expected_price,
        ),
    )


@router.get("/bookings/me")
def history(
    user: AuthenticatedUser,
    session: Database,
    section: Literal["upcoming", "past", "cancelled"] | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> HistoryPage:
    owned = Booking.user_id == user.id
    now = database_now(session)
    if section == "cancelled":
        owned &= Booking.status == "cancelled"
    elif section:
        condition = Event.starts_at > now if section == "upcoming" else Event.starts_at <= now
        owned &= (Booking.status == "confirmed") & Booking.event_id.in_(
            select(Event.id).where(condition)
        )
    total = session.scalar(select(func.count()).select_from(Booking).where(owned)) or 0
    query = session.execute(
        select(Booking, Event)
        .join(Event, Event.id == Booking.event_id)
        .where(owned)
        .order_by(Booking.booked_at.desc(), Booking.id.desc())
        .offset(offset)
        .limit(limit)
    )
    rows = query.all()
    extra = history_seats(session, [b.id for b, _ in rows])
    return HistoryPage(
        items=[
            BookingView.from_record(session, booking, event, now, extra) for booking, event in rows
        ],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("/bookings/{booking_id}/cancel")
def cancel(booking_id: UUID, user: AuthenticatedUser, session: Database) -> BookingView:
    return BookingView.from_record(session, *cancel_booking(session, booking_id, user.id))
