from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    HttpUrl,
    StringConstraints,
    field_validator,
    model_validator,
)

from ..seats import Auditorium

MAX_CAPACITY = 1_000_000
Category = Literal["movie", "concert", "comedy", "sports", "conference", "theatre"]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Description = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)
]
City = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Code = Annotated[
    str,
    StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z0-9_-]{1,32}$"),
    AfterValidator(str.upper),
]
Money = Annotated[Decimal, Field(ge=0, max_digits=10, decimal_places=2, allow_inf_nan=False)]
Seats = Annotated[int, Field(strict=True, gt=0, le=MAX_CAPACITY)]


def utc(value: datetime) -> datetime:
    return value.astimezone(UTC)


def upcoming(value: datetime) -> datetime:
    if value <= datetime.now(UTC):
        raise ValueError("Start time must be in the future")
    return utc(value)


def iso_datetime(value: object) -> datetime:
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            pass
    raise ValueError("Use an ISO 8601 timestamp with a UTC offset")


Timestamp = Annotated[AwareDatetime, BeforeValidator(iso_datetime), AfterValidator(utc)]
StartTime = Annotated[Timestamp, AfterValidator(upcoming)]


class EventCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: Code
    name: Title
    description: Description
    venue: Title
    city: City
    category: Category
    starts_at: StartTime
    ticket_price: Money
    capacity: Seats
    poster_url: HttpUrl | None = None
    banner_url: HttpUrl | None = None


class EventUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: Code | None = None
    name: Title | None = None
    description: Description | None = None
    venue: Title | None = None
    city: City | None = None
    category: Category | None = None
    starts_at: StartTime | None = None
    ticket_price: Money | None = None
    poster_url: HttpUrl | None = None
    banner_url: HttpUrl | None = None

    @model_validator(mode="after")
    def check_updates(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Provide at least one field to update")
        for name in self.model_fields_set - {"poster_url", "banner_url"}:
            if getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self


class EventView(BaseModel):
    seating: Auditorium | None = None
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    description: str
    venue: str
    city: str
    category: Category
    starts_at: Timestamp
    ticket_price: Decimal
    capacity: int
    available_seats: int
    poster_url: str | None
    banner_url: str | None
    is_simulated: bool
    created_at: Timestamp
    updated_at: Timestamp


class Pagination(BaseModel):
    model_config = ConfigDict(extra="forbid")

    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0, le=1_000_000)
    include_past: bool = False


class EventSearch(Pagination):
    availability: Literal["sold", "available", "past"] | None = None
    exclude_screenings: bool = False
    name: Title | None = None
    venue: Title | None = None
    city: City | None = None
    category: Category | None = None
    from_date: Timestamp | None = None
    to_date: Timestamp | None = None
    min_price: Money | None = None
    max_price: Money | None = None

    @field_validator("category", mode="before")
    @classmethod
    def normalize_category(cls, value: object) -> object:
        return value.strip().lower() if isinstance(value, str) else value

    @model_validator(mode="after")
    def check_ranges(self) -> Self:
        if (
            self.from_date is not None
            and self.to_date is not None
            and self.from_date > self.to_date
        ):
            raise ValueError("from_date must be before or equal to to_date")
        if (
            self.min_price is not None
            and self.max_price is not None
            and self.min_price > self.max_price
        ):
            raise ValueError("min_price must be less than or equal to max_price")
        return self


class EventPage(BaseModel):
    items: list[EventView]
    total: int
    limit: int
    offset: int


class SeatAddition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    seats: Seats
