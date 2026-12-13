from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from ..auth_limits import limit_authentication
from ..db.user import User
from .auth import AccessToken, Database, issue_token, unauthorized

router = APIRouter(prefix="/api/auth/demo", tags=["auth"])


class DemoCredentials(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    phone: Annotated[str, Field(pattern=r"^[0-9]{10}$")]
    code: Annotated[str, Field(pattern=r"^[0-9]{6}$")]


@router.get("/status")
def demo_status(request: Request, response: Response) -> dict[str, bool]:
    response.headers["Cache-Control"] = "no-store"
    return {"enabled": request.app.state.settings.demo_auth_enabled}


@router.post("", dependencies=[Depends(limit_authentication)])
def demo_login(
    payload: DemoCredentials, request: Request, response: Response, session: Database
) -> AccessToken:
    if not request.app.state.settings.demo_auth_enabled:
        raise HTTPException(404, "Not Found")
    if payload.phone != "0000000000" or payload.code != "000000":
        raise unauthorized()
    user = User(name="Demo guest", role="customer", is_demo=True)
    session.add(user)
    session.commit()
    return issue_token(user, request, response)
