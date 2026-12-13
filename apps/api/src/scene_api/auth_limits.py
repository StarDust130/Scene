from hashlib import sha256

from fastapi import HTTPException, Request
from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from .config import get_settings
from .db.auth_limit import AuthLimit
from .db.engine import create_db_engine
from .inventory import database_now


def current_second(session: Session) -> int:
    return int(database_now(session).timestamp())


def enforce(request: Request, buckets: list[tuple[str, int]]) -> None:
    with request.app.state.session_factory() as session:
        second = current_second(session)
        window = second // 60
        for bucket, limit in buckets:
            key = sha256(bucket.encode()).hexdigest()
            query = insert(AuthLimit).values(window=window, bucket=key, attempts=1)
            count = session.scalar(
                query.on_conflict_do_update(
                    index_elements=[AuthLimit.window, AuthLimit.bucket],
                    set_={"attempts": AuthLimit.attempts + 1},
                    where=AuthLimit.attempts < limit,
                ).returning(AuthLimit.attempts)
            )
            if count is None:
                session.commit()
                raise HTTPException(
                    429,
                    "Too many attempts. Try again shortly.",
                    headers={"Retry-After": str(60 - second % 60)},
                )
        session.commit()


def limit_authentication(request: Request) -> None:
    host = request.client.host if request.client else "unknown"
    route = request.scope["route"].path
    enforce(request, [(f"route:{route}:{host}", 10), ("global", 120)])


def limit_password_account(request: Request, email: str) -> None:
    enforce(request, [(f"login-account:{email.lower()}", 10)])


def cleanup(session: Session) -> int:
    old = current_second(session) // 60 - 1
    # Keep the previous minute as well so in-flight requests can finish.
    removed = session.scalars(
        delete(AuthLimit).where(AuthLimit.window < old).returning(AuthLimit.window)
    ).all()
    session.commit()
    return len(removed)


def main() -> None:
    engine = create_db_engine(get_settings().effective_database_url)
    try:
        with Session(engine) as session:
            print(f"Removed {cleanup(session)} expired authentication counters.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
