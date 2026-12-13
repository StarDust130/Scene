from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from psycopg.errors import UniqueViolation
from pwdlib import PasswordHash
from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db.session import get_db_session
from ..db.user import User

router = APIRouter(prefix="/api/auth", tags=["auth"])
passwords = PasswordHash.recommended()
Database = Annotated[Session, Depends(get_db_session)]


class Registration(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    email: Annotated[EmailStr, Field(max_length=254)]
    password: Annotated[str, Field(min_length=12, max_length=128, repr=False)]


class PublicUser(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    email: str
    role: Literal["customer", "admin"]


@router.post("/register", status_code=201)
def register(payload: Registration, session: Database) -> PublicUser:
    user = User(
        name=payload.name,
        email=payload.email.lower(),
        password_hash=passwords.hash(payload.password),
        role="customer",
    )
    session.add(user)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        if (
            isinstance(exc.orig, UniqueViolation)
            and exc.orig.diag.constraint_name == "uq_users_email"
        ):
            raise HTTPException(409, "Email is already registered.") from None
        raise
    return PublicUser.model_validate(user)
