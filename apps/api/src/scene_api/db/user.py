from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, String, false, func
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("email = lower(btrim(email))", name="ck_users_normalized_email"),
        CheckConstraint(
            "(NOT is_demo AND ((email IS NOT NULL AND password_hash IS NOT NULL) OR "
            "(email IS NULL AND password_hash IS NULL AND verified_phone IS NOT NULL "
            "AND role = 'customer'))) OR (is_demo AND email IS NULL AND password_hash IS NULL "
            "AND verified_phone IS NULL AND role = 'customer')",
            name="ck_users_credentials",
        ),
        CheckConstraint("role IN ('customer', 'admin')", name="ck_users_role"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str | None] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str | None] = mapped_column(String(255))
    verified_phone: Mapped[str | None] = mapped_column(String(16), unique=True)
    role: Mapped[str] = mapped_column(String(8), server_default="customer")
    is_demo: Mapped[bool] = mapped_column(server_default=false())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
