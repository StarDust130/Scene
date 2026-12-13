from datetime import UTC, datetime, timedelta
from secrets import token_urlsafe
from typing import Annotated, Literal
from uuid import UUID

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from psycopg.errors import UniqueViolation
from pwdlib import PasswordHash
from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db.session import get_db_session
from ..db.user import User

router = APIRouter(prefix="/api/auth", tags=["auth"])
passwords = PasswordHash.recommended()
dummy_hash = passwords.hash(token_urlsafe(32))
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


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    email: Annotated[EmailStr, Field(max_length=254)]
    password: Annotated[str, Field(min_length=1, max_length=128, repr=False)]


class AccessToken(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"


def unauthorized() -> HTTPException:
    return HTTPException(401, "Authentication failed.", headers={"WWW-Authenticate": "Bearer"})


@router.post("/login")
def login(
    payload: Credentials, request: Request, response: Response, session: Database
) -> AccessToken:
    user = session.scalar(select(User).where(User.email == payload.email.lower()))
    if (
        not passwords.verify(payload.password, user.password_hash if user else dummy_hash)
        or not user
    ):
        raise unauthorized()
    now = datetime.now(UTC)
    response.headers["Cache-Control"] = "no-store"
    return AccessToken(
        access_token=jwt.encode(
            {
                "sub": str(user.id),
                "iss": "scene",
                "aud": "scene-api",
                "iat": now,
                "exp": now + timedelta(minutes=30),
            },
            request.app.state.jwt_key,
            algorithm="HS256",
        )
    )
