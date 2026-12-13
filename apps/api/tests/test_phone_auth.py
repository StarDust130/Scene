from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from secrets import token_urlsafe

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import Engine, delete

from scene_api import message_central
from scene_api.config import Settings
from scene_api.db.phone import SmsChallenge
from scene_api.db.user import User
from scene_api.main import create_app

pytestmark = pytest.mark.usefixtures("clean_auth_limits")

PHONE = "+919876543210"
PROFILE = "/api/auth/me"


@pytest.fixture
def sms(db_engine: Engine, test_settings: Settings, monkeypatch: pytest.MonkeyPatch):
    settings = test_settings.model_copy(
        update={
            "test_database_url": db_engine.url.render_as_string(hide_password=False),
            "message_central_customer_id": "test-customer",
            "message_central_auth_token": SecretStr(token_urlsafe()),
        }
    )
    calls: list[str] = []

    def send(_token: str, mobile: str) -> tuple[str, int]:
        calls.append(mobile)
        return str(len(calls)), 60

    monkeypatch.setattr(message_central, "send_sms", send)
    monkeypatch.setattr(message_central, "validate_sms", lambda *args: args[-1] == "123456")
    with TestClient(create_app(settings)) as client:
        try:
            yield client, calls
        finally:
            with db_engine.begin() as connection:
                connection.execute(delete(SmsChallenge))
                connection.execute(delete(User).where(User.verified_phone == PHONE))


def send(client: TestClient, phone: str = PHONE):
    return client.post("/api/auth/phone/send", json={"phone": phone})


def verify(client: TestClient, challenge: str, code: str = "123456"):
    return client.post("/api/auth/phone/verify", json={"challenge_id": challenge, "code": code})


def test_unknown_native_challenge_is_rejected(sms: tuple[TestClient, list[str]]) -> None:
    client, _ = sms
    assert verify(client, "00000000-0000-4000-8000-000000000001").status_code == 401


def test_sms_creates_a_customer_and_rejects_replay(sms: tuple[TestClient, list[str]]) -> None:
    client, calls = sms
    issued = send(client)
    assert issued.status_code == 200
    assert issued.json()["resend_after"] == 60
    challenge = issued.json()["challenge_id"]
    session = verify(client, challenge)
    assert session.status_code == 200
    headers = {"Authorization": "Bearer " + session.json()["access_token"]}
    profile = client.get(PROFILE, headers=headers).json()
    assert profile["role"] == "customer" and profile["email"] is None
    assert PHONE not in str(profile)
    assert verify(client, challenge).status_code == 401
    assert calls == [PHONE[3:]]


def test_cooldown_blocks_duplicate_send(sms: tuple[TestClient, list[str]]) -> None:
    client, calls = sms
    assert send(client).status_code == 200
    rejected = send(client)
    assert rejected.status_code == 429
    assert 1 <= int(rejected.headers["Retry-After"]) <= 60
    assert len(calls) == 1


def test_five_failed_codes_lock_the_challenge(sms: tuple[TestClient, list[str]]) -> None:
    client, _ = sms
    challenge = send(client).json()["challenge_id"]
    for _ in range(5):
        assert verify(client, challenge, "654321").status_code == 401
    assert verify(client, challenge).status_code == 401


def test_daily_number_limit_persists_in_postgresql(
    sms: tuple[TestClient, list[str]], db_engine: Engine
) -> None:
    from scene_api.api import phone_auth

    client, calls = sms
    real_datetime = phone_auth.datetime

    class Clock(real_datetime):
        offset = 0

        @classmethod
        def now(cls, tz=None):
            return real_datetime(2026, 12, 13, 12, tzinfo=tz) + timedelta(seconds=cls.offset)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(phone_auth, "datetime", Clock)
        for offset in (0, 61, 122):
            Clock.offset = offset
            assert send(client).status_code == 200
        Clock.offset = 183
        assert send(client).status_code == 429
    with db_engine.connect() as connection:
        assert len(connection.execute(SmsChallenge.__table__.select()).all()) == 3
    assert len(calls) == 3


def test_global_daily_limit_is_atomic(sms: tuple[TestClient, list[str]]) -> None:
    client, calls = sms
    # Use two client identities to exercise the database limit independently of IP limits.
    other = TestClient(client.app, client=("another-client", 50000))
    with other, ThreadPoolExecutor(max_workers=4) as workers:
        statuses = list(
            workers.map(
                lambda i: send(client if i % 2 else other, f"+9198765432{i:02}").status_code,
                range(12),
            )
        )
    assert statuses.count(200) == 10
    assert statuses.count(429) == 2
    assert len(calls) == 10


def test_uncertain_provider_send_still_consumes_the_cooldown(
    sms: tuple[TestClient, list[str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    from fastapi import HTTPException

    client, _ = sms

    def unavailable(*_args: str) -> tuple[str, int]:
        raise HTTPException(503, "Provider timed out.")

    monkeypatch.setattr(message_central, "send_sms", unavailable)
    assert send(client).status_code == 503
    assert send(client).status_code == 429


def test_verified_number_and_provider_id_must_match(monkeypatch: pytest.MonkeyPatch) -> None:
    def wrong_number(*_args: object) -> message_central.VerificationData:
        return message_central.VerificationData(
            verificationId="123",
            mobileNumber="9876543211",
            verificationStatus="VERIFICATION_COMPLETED",
        )

    monkeypatch.setattr(message_central, "exchange", wrong_number)
    assert not message_central.validate_sms("fixture", "123", PHONE[3:], "123456")


def test_provider_request_contract(monkeypatch: pytest.MonkeyPatch) -> None:
    import json
    from urllib.parse import parse_qs, urlsplit

    from scene_api.message_central import HOST

    class Response:
        status = 200

        def read(self, size: int) -> bytes:
            assert size == 65537
            return json.dumps(
                {
                    "responseCode": 200,
                    "data": {
                        "verificationId": 123,
                        "mobileNumber": PHONE[3:],
                        "timeout": "60",
                        "verificationStatus": "VERIFICATION_COMPLETED",
                    },
                }
            ).encode()

    class Connection:
        def __init__(self, host: str, timeout: int) -> None:
            assert host == HOST and timeout == 8

        def request(self, method: str, path: str, headers: dict[str, str]) -> None:
            assert headers["authToken"] == "fixture"
            url = urlsplit(path)
            if method == "POST":
                assert url.path == "/verification/v3/send"
                assert parse_qs(url.query) == {
                    "countryCode": ["91"],
                    "flowType": ["SMS"],
                    "mobileNumber": [PHONE[3:]],
                    "otpLength": ["6"],
                }
            else:
                assert method == "GET" and url.path == "/verification/v3/validateOtp"
                assert parse_qs(url.query) == {"verificationId": ["123"], "code": ["012345"]}

        def getresponse(self) -> Response:
            return Response()

        def close(self) -> None:
            pass

    monkeypatch.setattr(message_central, "HTTPSConnection", Connection)
    assert message_central.send_sms("fixture", PHONE[3:]) == ("123", 60)
    assert message_central.validate_sms("fixture", "123", PHONE[3:], "012345")
