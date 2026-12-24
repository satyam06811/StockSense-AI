
"""FastAPI application entry point for StockSense AI."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.endpoints.health import health_check
from app.api.v1.router import api_router
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.db.init_db import init_database
from app.schemas.health import HealthResponse


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Manage application startup and shutdown lifecycle."""
    if settings.AUTO_CREATE_TABLES:
        init_database(create_db_if_missing=False)
    yield


def create_application() -> FastAPI:
    """Create and configure the FastAPI application instance."""

    application = FastAPI(
        title=settings.APP_NAME,
        description=settings.APP_DESCRIPTION,
        version=settings.APP_VERSION,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    # CORS Configuration
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(application)

    # Register API Routes
    application.include_router(
        api_router,
        prefix=settings.API_V1_PREFIX
    )

    @application.get("/", tags=["Root"], summary="API Root")
    def root() -> dict[str, str]:
        return {
            "app": settings.APP_NAME,
            "description": settings.APP_DESCRIPTION,
            "version": settings.APP_VERSION,
            "health": f"{settings.API_V1_PREFIX}/health",
            "docs": "/docs",
        }

    @application.get(
        "/health",
        response_model=HealthResponse,
        tags=["Health"],
        summary="Root Health Check",
    )
    def root_health() -> HealthResponse:
        return health_check()

    return application


# Create application only once
app = create_application()
