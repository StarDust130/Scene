from datetime import UTC, datetime, timedelta
from math import ceil
from typing import Annotated
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select, text, update
from sqlalchemy.dialects.postgresql import insert

from .. import message_central
from ..auth_limits import limit_authentication
from ..db.phone import SmsChallenge
from ..db.user import User
from .auth import AccessToken, Database, issue_token, unauthorized

router = APIRouter(prefix="/api/auth/phone", tags=["auth"])
INDIA = ZoneInfo("Asia/Kolkata")
COOLDOWN_SECONDS = 60
MAX_ATTEMPTS = 5
NUMBER_DAILY_LIMIT = 3
GLOBAL_DAILY_LIMIT = 10


class SendCode(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    phone: Annotated[str, Field(pattern=r"^\+91[6-9][0-9]{9}$")]


class VerifyCode(BaseModel):
    model_config = ConfigDict(extra="forbid")

    challenge_id: UUID
    code: Annotated[str, Field(strict=True, pattern=r"^[0-9]{6}$", repr=False)]


def configured_token(request: Request) -> str:
    settings = request.app.state.settings
    secret = settings.message_central_auth_token
    if settings.message_central_customer_id.strip() and secret:
        return secret.get_secret_value().strip()
    return ""


def throttled(message: str, seconds: float) -> HTTPException:
    return HTTPException(429, message, headers={"Retry-After": str(max(1, ceil(seconds)))})


@router.get("/status")
def phone_status(request: Request) -> dict[str, bool]:
    return {"enabled": bool(configured_token(request))}


@router.post("/send", dependencies=[Depends(limit_authentication)])
def send(
    payload: SendCode, request: Request, response: Response, session: Database
) -> dict[str, UUID | int]:
    token = configured_token(request)
    if not token:
        raise HTTPException(503, "Phone sign-in is unavailable.")
    # Serialize reservations across all API workers, including when the ledger is empty.
    session.execute(text("SELECT pg_advisory_xact_lock(382749041)"))
    now = datetime.now(UTC)
    local = now.astimezone(INDIA)
    day_start = local.replace(hour=0, minute=0, second=0, microsecond=0)
    day_left = (day_start + timedelta(days=1) - local).total_seconds()
    today = SmsChallenge.requested_at >= day_start
    same_number = SmsChallenge.phone == payload.phone
    previous = session.scalar(select(func.max(SmsChallenge.requested_at)).where(same_number))
    if previous is not None:
        remaining = COOLDOWN_SECONDS - (now - previous).total_seconds()
        if remaining > 0:
            raise throttled("Wait before requesting another code.", remaining)
    if (
        session.scalar(select(func.count()).select_from(SmsChallenge).where(today, same_number))
        or 0
    ) >= NUMBER_DAILY_LIMIT:
        raise throttled("This number has reached its daily SMS limit.", day_left)
    if (
        session.scalar(select(func.count()).select_from(SmsChallenge).where(today)) or 0
    ) >= GLOBAL_DAILY_LIMIT:
        raise throttled("Scene has reached its daily SMS limit.", day_left)
    session.execute(
        update(SmsChallenge).where(same_number, SmsChallenge.closed.is_(False)).values(closed=True)
    )
    challenge = SmsChallenge(
        id=uuid4(),
        phone=payload.phone,
        requested_at=now,
        expires_at=now,
    )
    session.add(challenge)
    # Count an ambiguous provider failure as a send. It could already have been billed.
    session.commit()
    provider_id, lifetime = message_central.send_sms(token, payload.phone[3:])
    challenge.verification_id = provider_id
    challenge.expires_at = now + timedelta(seconds=lifetime)
    session.commit()
    response.headers["Cache-Control"] = "no-store"
    return {"challenge_id": challenge.id, "resend_after": COOLDOWN_SECONDS}


@router.post("/verify", dependencies=[Depends(limit_authentication)])
def verify(
    payload: VerifyCode, request: Request, response: Response, session: Database
) -> AccessToken:
    challenge = session.scalar(
        select(SmsChallenge).where(SmsChallenge.id == payload.challenge_id).with_for_update()
    )
    if (
        challenge is None
        or challenge.closed
        or challenge.attempts >= MAX_ATTEMPTS
        or not challenge.verification_id
        or challenge.expires_at <= datetime.now(UTC)
    ):
        raise unauthorized()
    token = configured_token(request)
    if not token:
        raise HTTPException(503, "Phone sign-in is unavailable.")
    challenge.attempts += 1
    try:
        valid = message_central.validate_sms(
            token, challenge.verification_id, challenge.phone[3:], payload.code
        )
    except HTTPException:
        session.commit()
        raise
    if not valid:
        session.commit()
        raise HTTPException(401, "Invalid or expired verification code.")
    challenge.closed = True
    session.execute(
        insert(User)
        .values(id=uuid4(), name="Scene guest", verified_phone=challenge.phone, role="customer")
        .on_conflict_do_nothing(index_elements=[User.verified_phone])
    )
    user = session.scalar(select(User).where(User.verified_phone == challenge.phone))
    session.commit()
    if user is None or user.role != "customer":
        raise unauthorized()
    return issue_token(user, request, response)
