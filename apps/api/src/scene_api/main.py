from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from secrets import token_urlsafe

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from .api.auth import router as auth_router
from .api.bookings import router as bookings_router
from .api.cinema import router as cinema_router
from .api.demo_auth import router as demo_router
from .api.events import router as events_router
from .api.health import router as health_router
from .api.phone_auth import router as phone_router
from .config import Settings, get_settings
from .db.engine import create_db_engine
from .db.session import create_session_factory
from .errors import UnexpectedErrorMiddleware, register_exception_handlers
from .logging import configure_logging, get_logger
from .middleware import RequestContextMiddleware

logger = get_logger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create the application with validated settings and a managed DB engine."""
    app_settings = settings or get_settings()
    configure_logging(
        app_settings.log_level,
        json_logs=app_settings.app_env != "development",
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = create_db_engine(app_settings.effective_database_url)
        app.state.engine = engine
        app.state.session_factory = create_session_factory(engine)
        logger.info("application_started", environment=app_settings.app_env)
        try:
            yield
        finally:
            engine.dispose()
            logger.info("application_stopped", environment=app_settings.app_env)

    application = FastAPI(title="Scene API", version="0.1.0", lifespan=lifespan)
    application.state.settings = app_settings
    secret = app_settings.jwt_secret
    application.state.jwt_key = (secret.get_secret_value() if secret else "") or token_urlsafe(48)

    application.add_middleware(UnexpectedErrorMiddleware)
    application.add_middleware(GZipMiddleware, minimum_size=1000)
    if app_settings.cors_origins:
        application.add_middleware(
            CORSMiddleware,
            allow_origins=app_settings.cors_origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
            expose_headers=["X-Request-ID", "Retry-After"],
        )
    application.add_middleware(RequestContextMiddleware)
    register_exception_handlers(application)
    application.include_router(health_router)
    application.include_router(auth_router)
    application.include_router(events_router)
    application.include_router(bookings_router)
    application.include_router(cinema_router)
    application.include_router(demo_router)
    application.include_router(phone_router)
    return application
