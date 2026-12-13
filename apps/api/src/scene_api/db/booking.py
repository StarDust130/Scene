from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base

BookingStatus = Literal["confirmed", "cancelled"]


class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (
        CheckConstraint("tickets BETWEEN 1 AND 1000000", name="ck_bookings_quantity"),
        CheckConstraint("unit_price BETWEEN 0 AND 99999999.99", name="ck_bookings_unit_price"),
        CheckConstraint("total_price = unit_price * tickets", name="ck_bookings_total_price"),
        CheckConstraint(
            "(status = 'confirmed' AND cancelled_at IS NULL) OR "
            "(status = 'cancelled' AND cancelled_at IS NOT NULL AND cancelled_at >= booked_at)",
            name="ck_bookings_status_time",
        ),
        CheckConstraint(
            "(status = 'confirmed' AND cancellation_reason IS NULL) OR "
            "(status = 'cancelled' AND cancellation_reason IS NOT NULL AND "
            "(cancellation_reason = 'user' OR (cancellation_reason = 'demo_expired' "
            "AND expires_at IS NOT NULL)))",
            name="ck_bookings_cancellation_reason",
        ),
        Index(
            "ix_bookings_demo_expiry",
            "expires_at",
            postgresql_where=text("status = 'confirmed' AND expires_at IS NOT NULL"),
        ),
        UniqueConstraint("id", "event_id", name="uq_booking_event"),
        UniqueConstraint("user_id", "idempotency_key", name="uq_bookings_user_key"),
        Index("ix_bookings_user_history", "user_id", "booked_at", "id"),
        Index("ix_bookings_event_status", "event_id", "status"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    event_id: Mapped[UUID] = mapped_column(ForeignKey("events.id", ondelete="RESTRICT"))
    idempotency_key: Mapped[str | None] = mapped_column(String(128))
    explicit_seats: Mapped[bool] = mapped_column(server_default="false", default=False)
    tickets: Mapped[int]
    unit_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    total_price: Mapped[Decimal] = mapped_column(Numeric(16, 2))
    booked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[BookingStatus] = mapped_column(String(10))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancellation_reason: Mapped[str | None] = mapped_column(String(16))
