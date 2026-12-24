"""Version 1 API router aggregating all endpoint modules."""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    analytics,
    auth,
    businesses,
    customer_intelligence,
    forecasting,
    health,
    inventory,
    system,
    uploads,
)

api_router = APIRouter()
api_router.include_router(health.router, tags=["Health"])
api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
api_router.include_router(
    businesses.router, prefix="/businesses", tags=["Businesses"]
)
api_router.include_router(
    uploads.router,
    prefix="/businesses/{business_id}/uploads",
    tags=["Data Uploads & Cleaning"],
)
api_router.include_router(
    analytics.router,
    prefix="/businesses/{business_id}/analytics/sales",
    tags=["Sales Analytics"],
)
api_router.include_router(
    customer_intelligence.router,
    prefix="/businesses/{business_id}/analytics/customers",
    tags=["Customer Intelligence"],
)
api_router.include_router(
    forecasting.router,
    prefix="/businesses/{business_id}/forecasting",
    tags=["Demand Forecasting"],
)
api_router.include_router(
    inventory.router,
    prefix="/businesses/{business_id}/inventory",
    tags=["Inventory Intelligence"],
)
api_router.include_router(system.router, prefix="/system", tags=["System"])
