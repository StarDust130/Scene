from datetime import datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, Query, Request
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select

from ..booking_service import cancel_booking, create_booking
from ..db.booking import Booking, BookingStatus
from ..db.event import Event
from ..inventory import database_now
from .auth import AuthenticatedUser, Database
from .event_schemas import Seats, Timestamp

router = APIRouter(prefix="/api", tags=["bookings"])


class BookingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tickets: Seats


class BookingEvent(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    venue: str
    city: str
    starts_at: Timestamp
    archived_at: Timestamp | None


class BookingView(BaseModel):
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
    def from_record(cls, row: Booking, event: Event, now: datetime) -> "BookingView":
        return cls(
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
        *create_booking(
            session, event_id, user.id, payload.tickets, idempotency_key, request.app.state.settings
        )
    )


@router.get("/bookings/me")
def history(
    user: AuthenticatedUser,
    session: Database,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> HistoryPage:
    owned = Booking.user_id == user.id
    total = session.scalar(select(func.count()).select_from(Booking).where(owned)) or 0
    now = database_now(session)
    rows = session.execute(
        select(Booking, Event)
        .join(Event, Event.id == Booking.event_id)
        .where(owned)
        .order_by(Booking.booked_at.desc(), Booking.id.desc())
        .offset(offset)
        .limit(limit)
    )
    return HistoryPage(
        items=[BookingView.from_record(booking, event, now) for booking, event in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("/bookings/{booking_id}/cancel")
def cancel(booking_id: UUID, user: AuthenticatedUser, session: Database) -> BookingView:
    return BookingView.from_record(*cancel_booking(session, booking_id, user.id))
