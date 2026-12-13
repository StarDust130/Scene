from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ..db.session import get_db_session
from ..errors import ErrorResponse
from ..logging import get_logger

router = APIRouter(prefix="/api", tags=["health"])
logger = get_logger(__name__)


class HealthResponse(BaseModel):
    status: Literal["ok"]


class ReadinessResponse(BaseModel):
    status: Literal["ready"]
    database: Literal["ok"]


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok")


@router.get(
    "/health/ready",
    response_model=ReadinessResponse,
    responses={503: {"model": ErrorResponse}},
)
def readiness(
    session: Annotated[Session, Depends(get_db_session)],
) -> ReadinessResponse:
    try:
        value = session.execute(text("SELECT 1")).scalar_one()
    except SQLAlchemyError as exc:
        logger.warning("database_not_ready", exception_type=type(exc).__name__)
        raise HTTPException(status_code=503, detail="Database is not ready.") from None

    if value != 1:
        logger.warning("database_readiness_check_failed")
        raise HTTPException(status_code=503, detail="Database is not ready.")

    return ReadinessResponse(status="ready", database="ok")
