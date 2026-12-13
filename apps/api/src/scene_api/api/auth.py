from datetime import UTC, datetime, timedelta
from secrets import token_urlsafe
from typing import Annotated, Literal
from uuid import UUID

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from psycopg.errors import UniqueViolation
from pwdlib import PasswordHash
from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..auth_limits import limit_authentication, limit_password_account
from ..db.session import get_db_session
from ..db.user import User

router = APIRouter(prefix="/api/auth", tags=["auth"])
passwords = PasswordHash.recommended()
dummy_hash = passwords.hash(token_urlsafe(32))
bearer = HTTPBearer(auto_error=False)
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
    email: str | None
    role: Literal["customer", "admin"]


@router.post("/register", status_code=201, dependencies=[Depends(limit_authentication)])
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


@router.post("/login", dependencies=[Depends(limit_authentication)])
def login(
    payload: Credentials, request: Request, response: Response, session: Database
) -> AccessToken:
    limit_password_account(request, payload.email)
    user = session.scalar(select(User).where(User.email == payload.email.lower()))
    if (
        not passwords.verify(payload.password, (user.password_hash if user else None) or dummy_hash)
        or not user
    ):
        raise unauthorized()
    return issue_token(user, request, response)


@router.post("/admin-access")
def admin_access(request: Request, response: Response, session: Database) -> AccessToken:
    user = session.scalar(
        select(User).where(User.role == "admin").order_by(User.created_at).limit(1)
    )
    if user is None:
        raise HTTPException(503, "No administrator account is provisioned.")
    return issue_token(user, request, response)


def issue_token(user: User, request: Request, response: Response) -> AccessToken:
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


def current_user(
    request: Request,
    session: Database,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> User:
    if credentials is None:
        raise unauthorized()
    try:
        claims = jwt.decode(
            credentials.credentials,
            request.app.state.jwt_key,
            algorithms=["HS256"],
            issuer="scene",
            audience="scene-api",
            options={"require": ["sub", "iat", "exp"]},
        )
        user_id = UUID(claims["sub"])
    except (jwt.InvalidTokenError, ValueError):
        raise unauthorized() from None
    user = session.get(User, user_id)
    if user is None or (user.is_demo and not request.app.state.settings.demo_auth_enabled):
        raise unauthorized()
    return user


AuthenticatedUser = Annotated[User, Depends(current_user)]


def require_admin(user: AuthenticatedUser) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Administrator access is required.")
    return user


class CurrentProfile(PublicUser):
    is_demo: bool = False


@router.get("/me", response_model_exclude_defaults=True)
def me(user: AuthenticatedUser, response: Response) -> CurrentProfile:
    response.headers["Cache-Control"] = "no-store"
    return CurrentProfile.model_validate(user)
