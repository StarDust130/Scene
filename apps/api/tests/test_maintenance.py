from datetime import UTC, datetime
from typing import Any, cast

import pytest
from sqlalchemy.orm import Session


def test_bootstrap_runs_each_idempotent_step(monkeypatch: pytest.MonkeyPatch) -> None:
    from scene_api import maintenance

    calls: list[tuple[str, Any]] = []
    monkeypatch.setattr(maintenance, "seed", lambda session: 2)
    monkeypatch.setattr(maintenance, "season", lambda session: calls.append(("season", session)))
    monkeypatch.setattr(
        maintenance, "generate", lambda session, deadline: calls.append(("generate", deadline)) or 5
    )
    monkeypatch.setattr(maintenance.demo_inventory, "cleanup", lambda session: 3)
    monkeypatch.setattr(maintenance.auth_limits, "cleanup", lambda session: 4)

    session = cast(Session, object())
    assert maintenance.bootstrap(session) == {
        "seeded_events": 2,
        "created_screenings": 5,
        "released_demo_seats": 3,
        "removed_auth_counters": 4,
    }
    assert calls[0] == ("season", session)
    assert calls[1][0] == "generate"
    assert calls[1][1] > datetime.now(UTC)


def test_maintenance_runs_generation_and_cleanups(monkeypatch: pytest.MonkeyPatch) -> None:
    from scene_api import maintenance

    calls: list[tuple[str, Any]] = []
    monkeypatch.setattr(
        maintenance, "generate", lambda session, deadline: calls.append(("generate", deadline)) or 6
    )
    monkeypatch.setattr(
        maintenance.demo_inventory, "cleanup", lambda session: calls.append(("demo", session)) or 2
    )
    monkeypatch.setattr(
        maintenance.auth_limits, "cleanup", lambda session: calls.append(("auth", session)) or 1
    )

    session = cast(Session, object())
    assert maintenance.maintain(session) == {
        "created_screenings": 6,
        "released_demo_seats": 2,
        "removed_auth_counters": 1,
    }
    assert calls[0][0] == "generate"
    assert calls[0][1] > datetime.now(UTC)
    assert calls[1:] == [("demo", session), ("auth", session)]
