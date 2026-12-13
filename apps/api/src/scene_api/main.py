from fastapi import FastAPI


def create_app() -> FastAPI:
    """Create the application. Business endpoints will be added test-first."""
    return FastAPI(title="Scene API", version="0.1.0")
