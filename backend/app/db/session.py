"""SQLAlchemy engine, session factory, and connectivity check."""

from typing import Dict, Generator

from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

_db_uri = settings.sqlalchemy_database_uri
_is_sqlite = _db_uri.startswith("sqlite")

engine = create_engine(
    _db_uri,
    echo=settings.DB_ECHO,
    pool_pre_ping=True,
    **({} if _is_sqlite else {"pool_size": settings.DB_POOL_SIZE, "max_overflow": settings.DB_MAX_OVERFLOW}),
    connect_args={"check_same_thread": False} if _is_sqlite else {"connect_timeout": 2},
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
    class_=Session,
)


def get_db() -> Generator[Session, None, None]:
    """Yield a database session per request and ensure cleanup."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database_connection() -> Dict[str, str]:
    """Probe MySQL connectivity without raising on unavailable local DB."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return {
            "status": "connected",
            "dialect": engine.dialect.name,
            "database": settings.DB_NAME,
            "host": f"{settings.DB_HOST}:{settings.DB_PORT}",
            "detail": "MySQL connection verified.",
        }
    except SQLAlchemyError as exc:
        return {
            "status": "disconnected",
            "dialect": engine.dialect.name,
            "database": settings.DB_NAME,
            "host": f"{settings.DB_HOST}:{settings.DB_PORT}",
            "detail": f"Database unavailable: {exc.__class__.__name__}",
        }
