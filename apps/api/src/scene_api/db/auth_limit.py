from sqlalchemy import BigInteger, String
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class AuthLimit(Base):
    __tablename__ = "auth_limits"

    window: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    bucket: Mapped[str] = mapped_column(String(64), primary_key=True)
    attempts: Mapped[int]
