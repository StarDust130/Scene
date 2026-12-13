from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, Index, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (
        CheckConstraint("ticket_price BETWEEN 0 AND 99999999.99", name="ck_events_price"),
        CheckConstraint("capacity BETWEEN 1 AND 1000000", name="ck_events_capacity"),
        CheckConstraint("available_seats BETWEEN 0 AND capacity", name="ck_events_inventory"),
        CheckConstraint(
            "category IN ('movie', 'concert', 'comedy', 'sports', 'conference', 'theatre')",
            name="ck_events_category",
        ),
        CheckConstraint("code = upper(btrim(code))", name="ck_events_code"),
        Index("ix_events_start_code", "starts_at", "code"),
        Index("ix_events_category_start", "category", "starts_at"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text)
    venue: Mapped[str] = mapped_column(String(160))
    city: Mapped[str] = mapped_column(String(80))
    category: Mapped[str] = mapped_column(String(16))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ticket_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    capacity: Mapped[int]
    available_seats: Mapped[int]
    poster_url: Mapped[str | None] = mapped_column(String(2048))
    banner_url: Mapped[str | None] = mapped_column(String(2048))
    is_simulated: Mapped[bool] = mapped_column(default=False, server_default="false")
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
