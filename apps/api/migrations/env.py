from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool
from sqlalchemy.engine import URL

from scene_api.config import get_settings
from scene_api.db.auth_limit import AuthLimit
from scene_api.db.base import Base
from scene_api.db.booking import Booking
from scene_api.db.cinema import Screening
from scene_api.db.event import Event
from scene_api.db.phone import SmsChallenge
from scene_api.db.seat import Allocation
from scene_api.db.user import User

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata
assert all(
    model.metadata is target_metadata
    for model in (User, SmsChallenge, Event, Booking, AuthLimit, Screening, Allocation)
)


def get_database_url() -> str | URL:
    """Prefer an explicit Alembic URL (used by tests), otherwise load settings."""
    if "database_url" in config.attributes:
        return config.attributes["database_url"]
    configured_url = config.get_main_option("sqlalchemy.url")
    if configured_url:
        return configured_url
    return get_settings().effective_database_url


def run_migrations_offline() -> None:
    context.configure(
        url=get_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = create_engine(get_database_url(), poolclass=pool.NullPool)

    try:
        with connectable.connect() as connection:
            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                compare_type=True,
            )

            with context.begin_transaction():
                context.run_migrations()
    finally:
        connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
