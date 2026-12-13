from sqlalchemy import create_engine
from sqlalchemy.engine import Engine


def create_db_engine(database_url: str) -> Engine:
    """Create a PostgreSQL engine with liveness checks for pooled connections."""
    return create_engine(database_url, pool_pre_ping=True)
