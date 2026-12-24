"""Health check endpoints for StockSense AI."""

from datetime import datetime, timezone

from fastapi import APIRouter

from app.core.config import settings
from app.db.session import check_database_connection
from app.schemas.health import DatabaseStatus, HealthResponse

router = APIRouter()


@router.get("/health", response_model=HealthResponse, summary="API and database health check")
def health_check() -> HealthResponse:
    """Return service health metadata and live MySQL connection status."""
    db_info = check_database_connection()
    return HealthResponse(
        status="healthy",
        app_name=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.APP_ENV,
        timestamp=datetime.now(timezone.utc),
        database=DatabaseStatus(**db_info),
    )


@router.get("/health/db", response_model=DatabaseStatus, summary="Database connectivity check")
def database_health_check() -> DatabaseStatus:
    """Return MySQL connectivity diagnostics."""
    return DatabaseStatus(**check_database_connection())
