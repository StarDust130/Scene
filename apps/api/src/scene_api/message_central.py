from http.client import HTTPException as HttpProtocolError
from http.client import HTTPSConnection
from urllib.parse import urlencode

from fastapi import HTTPException
from pydantic import BaseModel, ValidationError

HOST = "cpaas.messagecentral.com"


class VerificationData(BaseModel):
    verificationId: str | int
    mobileNumber: str | int
    timeout: str | int | None = None
    verificationStatus: str | None = None


class ProviderResponse(BaseModel):
    responseCode: int
    data: dict[str, object] | None = None


def exchange(
    method: str, endpoint: str, token: str, parameters: dict[str, str]
) -> VerificationData | None:
    # The provider requires the OTP in its validation query. This connection performs
    # no automatic redirects, retries, or URL logging.
    connection = HTTPSConnection(HOST, timeout=8)
    try:
        connection.request(
            method,
            f"/verification/v3/{endpoint}?{urlencode(parameters)}",
            headers={"authToken": token, "Accept": "application/json"},
        )
        response = connection.getresponse()
        if response.status in {400, 404, 422} and endpoint == "validateOtp":
            return None
        if response.status != 200:
            raise HTTPException(503, "SMS verification is temporarily unavailable.")
        body = response.read(65537)
        if len(body) > 65536:
            raise HTTPException(503, "SMS verification is temporarily unavailable.")
        result = ProviderResponse.model_validate_json(body)
        if result.responseCode != 200:
            return None
        return VerificationData.model_validate(result.data)
    except (OSError, HttpProtocolError, ValidationError):
        raise HTTPException(503, "SMS verification is temporarily unavailable.") from None
    finally:
        connection.close()


def send_sms(token: str, mobile: str) -> tuple[str, int]:
    result = exchange(
        "POST",
        "send",
        token,
        {
            "countryCode": "91",
            "mobileNumber": mobile,
            "flowType": "SMS",
            "otpLength": "6",
        },
    )
    if result is None or str(result.mobileNumber) != mobile:
        raise HTTPException(503, "The SMS provider could not confirm the request.")
    verification_id = str(result.verificationId)
    if not verification_id.isascii() or not verification_id.isdigit() or len(verification_id) > 64:
        raise HTTPException(503, "The SMS provider returned an invalid challenge.")
    try:
        lifetime = int(result.timeout) if result.timeout is not None else 60
    except ValueError:
        lifetime = 60
    return verification_id, max(1, min(lifetime, 300))


def validate_sms(token: str, verification_id: str, mobile: str, code: str) -> bool:
    result = exchange(
        "GET",
        "validateOtp",
        token,
        {
            "verificationId": verification_id,
            "code": code,
        },
    )
    return (
        result is not None
        and str(result.verificationId) == verification_id
        and str(result.mobileNumber) == mobile
        and result.verificationStatus == "VERIFICATION_COMPLETED"
    )
