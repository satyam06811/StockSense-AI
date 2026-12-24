"""Protected ML Demand Forecasting API endpoints."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_owned_business
from app.models.business import Business
from app.schemas.forecasting import (
    DemandForecastResponse,
    ForecastProductsResponse,
)
from app.services.forecasting import (
    get_forecast_products,
    run_product_demand_forecast,
)

router = APIRouter()


@router.get(
    "/products",
    response_model=ForecastProductsResponse,
    summary="List products with historical depth & ML suitability status",
)
def read_forecastable_products(
    business: Business = Depends(get_owned_business),
    db: Session = Depends(get_db),
) -> ForecastProductsResponse:
    """List distinct SKUs sold by the owned business for forecast selection."""
    return ForecastProductsResponse(**get_forecast_products(db, business.id))


@router.get(
    "/predict",
    response_model=DemandForecastResponse,
    summary="Train, evaluate chronologically, and forecast 7/30/60-day SKU demand",
)
def predict_product_demand(
    stock_code: str = Query(..., min_length=1),
    horizon_days: int = Query(default=30),
    model_choice: Literal["auto", "baseline", "random_forest", "xgboost"] = Query(
        default="auto"
    ),
    business: Business = Depends(get_owned_business),
    db: Session = Depends(get_db),
) -> DemandForecastResponse:
    """Run leakage-free chronological splits, model comparison, and multi-horizon forecast."""
    if horizon_days not in (7, 30, 60):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid horizon_days: supported horizons are 7, 30, or 60 days.",
        )
    payload = run_product_demand_forecast(
        db=db,
        business_id=business.id,
        stock_code=stock_code.strip(),
        horizon_days=horizon_days,
        model_choice=model_choice,
    )
    return DemandForecastResponse(**payload)
