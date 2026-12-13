from datetime import date, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import ARRAY, INTEGER, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class Movie(Base):
    __tablename__ = "movies"
    id: Mapped[str] = mapped_column(primary_key=True)
    details: Mapped[dict[str, Any]] = mapped_column(JSONB)
    synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    trailer: Mapped[str | None]


class ProviderUsage(Base):
    __tablename__ = "provider_usage"
    day: Mapped[date] = mapped_column(primary_key=True)
    requests: Mapped[int]


class Cinema(Base):
    __tablename__ = "cinemas"
    id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    city: Mapped[str] = mapped_column(index=True)
    address: Mapped[str | None]
    brand: Mapped[str | None]
    lat: Mapped[float | None]
    lon: Mapped[float | None]
    source: Mapped[str]
    imported_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    active: Mapped[bool] = mapped_column(default=True)


class Screen(Base):
    __tablename__ = "screens"
    __table_args__ = (UniqueConstraint("cinema_id", "name"),)
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    cinema_id: Mapped[str] = mapped_column(ForeignKey("cinemas.id"))
    name: Mapped[str]
    rows: Mapped[int]
    blocks: Mapped[list[int]] = mapped_column(ARRAY(INTEGER))
    active: Mapped[bool] = mapped_column(default=True)


class Screening(Base):
    __tablename__ = "screenings"
    event_id: Mapped[UUID] = mapped_column(ForeignKey("events.id"), primary_key=True)
    screen_id: Mapped[UUID] = mapped_column(ForeignKey("screens.id"), index=True)
    movie_id: Mapped[str] = mapped_column(ForeignKey("movies.id"), index=True)
    occurrence: Mapped[str | None] = mapped_column(unique=True)
    language: Mapped[str]
    presentation: Mapped[str]
    duration: Mapped[int]
    rows: Mapped[int]
    blocks: Mapped[list[int]] = mapped_column(ARRAY(INTEGER))
