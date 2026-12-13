from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, ForeignKeyConstraint, Index, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class Seat(Base):
    __tablename__ = "screening_seats"
    __table_args__ = (
        UniqueConstraint("id", "event_id"),
        UniqueConstraint("event_id", "row_name", "number"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    event_id: Mapped[UUID] = mapped_column(ForeignKey("screenings.event_id"))
    row_name: Mapped[str]
    number: Mapped[int]
    block: Mapped[int]
    blocked: Mapped[bool] = mapped_column(server_default=text("false"))

    @property
    def label(self) -> str:
        return f"{self.row_name}{self.number}"


class Allocation(Base):
    __tablename__ = "booking_seats"
    __table_args__ = (
        ForeignKeyConstraint(["booking_id", "event_id"], ["bookings.id", "bookings.event_id"]),
        ForeignKeyConstraint(
            ["seat_id", "event_id"], ["screening_seats.id", "screening_seats.event_id"]
        ),
        Index(
            "uq_active_seat", "seat_id", unique=True, postgresql_where=text("released_at IS NULL")
        ),
    )
    booking_id: Mapped[UUID] = mapped_column(primary_key=True)
    seat_id: Mapped[UUID] = mapped_column(primary_key=True)
    event_id: Mapped[UUID]
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
