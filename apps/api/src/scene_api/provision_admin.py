"""Create a new administrator from a trusted terminal."""

import argparse
import sys
from getpass import getpass

from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from .api.auth import Registration, passwords
from .config import get_settings
from .db.engine import create_db_engine
from .db.session import create_session_factory
from .db.user import User


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a new Scene administrator.")
    parser.add_argument("email")
    parser.add_argument("--name", required=True)
    parser.add_argument(
        "--password-stdin",
        action="store_true",
        help="Read the password from the first line of standard input instead of prompting.",
    )
    args = parser.parse_args()
    if args.password_stdin:
        password = sys.stdin.readline().rstrip("\r\n")
    else:
        password = getpass("Password: ")
        if password != getpass("Confirm password: "):
            parser.exit(1, "Passwords did not match.\n")
    try:
        data = Registration(name=args.name, email=args.email, password=password)
    except ValidationError:
        parser.exit(1, "Invalid name, email, or password. Use 12–128 password characters.\n")
    engine = create_db_engine(get_settings().effective_database_url)
    try:
        with create_session_factory(engine)() as session:
            session.add(
                User(
                    name=data.name,
                    email=data.email.lower(),
                    password_hash=passwords.hash(data.password),
                    role="admin",
                )
            )
            session.commit()
    except IntegrityError:
        parser.exit(1, "Could not create administrator. Check whether the email already exists.\n")
    finally:
        engine.dispose()
    print("Administrator created.")


if __name__ == "__main__":
    main()
