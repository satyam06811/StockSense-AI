"""Pydantic schemas for Phase 7 Machine Learning Demand Forecasting."""

from datetime import date
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class ForecastableProductItem(BaseModel):
    """Product summary showing available historical depth for forecasting."""

    stock_code: str
    description: str
    active_sale_days: int
    calendar_span_days: int
    total_units_sold: int
    total_revenue: float
    min_date: Optional[date] = None
    max_date: Optional[date] = None
    ml_suitable: bool
    xgboost_suitable: bool


class ForecastProductsResponse(BaseModel):
    """Available products for demand forecasting selection."""

    business_id: int
    has_data: bool
    products: List[ForecastableProductItem] = Field(default_factory=list)


class ChronologicalSplitInfo(BaseModel):
    """Strict chronological train/validation/test split metadata."""

    total_daily_observations: int
    missing_dates_filled: int
    feature_rows_usable: int
    train_rows: int
    validation_rows: int
    test_rows: int
    train_start: Optional[date] = None
    train_end: Optional[date] = None
    validation_start: Optional[date] = None
    validation_end: Optional[date] = None
    test_start: Optional[date] = None
    test_end: Optional[date] = None
    features_used: List[str] = Field(default_factory=list)


class ModelMetrics(BaseModel):
    """MAE, RMSE, and conditional MAPE on validation & test splits."""

    mae: Optional[float] = None
    rmse: Optional[float] = None
    mape_pct: Optional[float] = None
    mape_note: str


class ModelComparisonEntry(BaseModel):
    """Evaluated forecasting model summary."""

    model_key: Literal["baseline", "random_forest", "xgboost"]
    model_name: str
    status: Literal["evaluated", "skipped"]
    is_best_model: bool = False
    is_selected_for_forecast: bool = False
    skip_reason: Optional[str] = None
    validation_metrics: Optional[ModelMetrics] = None
    test_metrics: Optional[ModelMetrics] = None


class ForecastPoint(BaseModel):
    """Single historical actual or future predicted demand point."""

    date: date
    actual_units: Optional[float] = None
    backtest_predicted_units: Optional[float] = None
    predicted_units: Optional[float] = None
    lower_bound: Optional[float] = None
    upper_bound: Optional[float] = None
    is_predicted: bool


class HorizonSummary(BaseModel):
    """Aggregated demand projection for a specific horizon (7, 30, or 60 days)."""

    horizon_days: Literal[7, 30, 60]
    total_predicted_units: float
    avg_daily_units: float
    peak_day: Optional[date] = None
    peak_day_units: Optional[float] = None


class DemandForecastResponse(BaseModel):
    """Complete demand forecasting, model evaluation, and horizon response."""

    business_id: int
    stock_code: str
    description: str
    has_data: bool
    is_sufficient_for_ml: bool
    selected_horizon_days: Literal[7, 30, 60]
    selected_model_key: Optional[str] = None
    selected_model_name: Optional[str] = None
    reliability_assessment: str
    split_info: Optional[ChronologicalSplitInfo] = None
    model_comparison: List[ModelComparisonEntry] = Field(default_factory=list)
    horizon_summaries: List[HorizonSummary] = Field(default_factory=list)
    series: List[ForecastPoint] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
