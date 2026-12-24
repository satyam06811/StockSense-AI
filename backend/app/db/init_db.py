"""Database initialization and schema creation utility."""

import logging
from urllib.parse import quote_plus

from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

import app.models  # noqa: F401 - ensures all ORM models register with Base.metadata
from app.core.config import settings
from app.db.base import Base
from app.db.session import engine

logger = logging.getLogger(__name__)


def ensure_mysql_database_exists() -> None:
    """Create the target MySQL database if missing when using standard DB_* settings."""
    if settings.DATABASE_URL:
        return
    encoded_user = quote_plus(settings.DB_USER)
    encoded_password = quote_plus(settings.DB_PASSWORD)
    server_uri = (
        f"mysql+pymysql://{encoded_user}:{encoded_password}"
        f"@{settings.DB_HOST}:{settings.DB_PORT}/?charset=utf8mb4"
    )
    server_engine = create_engine(server_uri, connect_args={"connect_timeout": 2})
    try:
        with server_engine.connect() as conn:
            safe_db = settings.DB_NAME.replace("`", "")
            conn.execute(
                text(
                    f"CREATE DATABASE IF NOT EXISTS `{safe_db}` "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
            )
            conn.commit()
    finally:
        server_engine.dispose()


def init_database(create_db_if_missing: bool = True) -> bool:
    """Create database tables if database is reachable; returns True on success."""
    try:
        if create_db_if_missing:
            ensure_mysql_database_exists()
        Base.metadata.create_all(bind=engine)
        logger.info("Database tables verified/created successfully.")
        return True
    except SQLAlchemyError as exc:
        logger.warning("Could not initialize database tables: %s", exc.__class__.__name__)
        return False


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    success = init_database(create_db_if_missing=True)
    if not success:
        raise SystemExit(1)
