"""Pydantic schemas for Phase 4 Sales Analytics and SQL Analytics Engine."""

from datetime import date
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class DateBounds(BaseModel):
    min_date: Optional[date] = None
    max_date: Optional[date] = None


class ProductFilterOption(BaseModel):
    stock_code: str
    description: str


class AnalyticsFilterOptionsResponse(BaseModel):
    business_id: int
    has_data: bool
    date_bounds: DateBounds
    products: List[ProductFilterOption] = Field(default_factory=list)
    countries: List[str] = Field(default_factory=list)


class SalesKpiSummary(BaseModel):
    total_revenue: float
    total_orders: int
    total_units_sold: int
    unique_products: int
    unique_customers: int
    guest_orders: int
    average_order_value: float
    latest_period_revenue_growth_pct: Optional[float] = None
    overall_revenue_growth_pct: Optional[float] = None


class SalesSummaryResponse(BaseModel):
    business_id: int
    has_data: bool
    revenue_definition: str
    cancellation_policy: str
    kpis: SalesKpiSummary
    date_bounds: DateBounds


class SalesTrendPoint(BaseModel):
    period: str
    revenue: float
    orders: int
    units_sold: int
    previous_revenue: Optional[float] = None
    revenue_growth_pct: Optional[float] = None


class SalesTrendsResponse(BaseModel):
    business_id: int
    granularity: Literal["daily", "weekly", "monthly", "yearly"]
    has_data: bool
    total_periods: int
    latest_growth_pct: Optional[float] = None
    series: List[SalesTrendPoint] = Field(default_factory=list)


class ProductPerformanceItem(BaseModel):
    rank: int
    stock_code: str
    description: str
    units_sold: int
    orders: int
    revenue: float
    avg_unit_price: float
    revenue_share_pct: float


class ProductAnalyticsResponse(BaseModel):
    business_id: int
    has_data: bool
    total_unique_products: int
    top_selling_products: List[ProductPerformanceItem] = Field(default_factory=list)
    least_selling_products: List[ProductPerformanceItem] = Field(default_factory=list)
    product_revenue_breakdown: List[ProductPerformanceItem] = Field(default_factory=list)


class CountryRevenueItem(BaseModel):
    rank: int
    country: str
    revenue: float
    orders: int
    units_sold: int
    unique_customers: int
    revenue_share_pct: float


class CountryAnalyticsResponse(BaseModel):
    business_id: int
    has_data: bool
    total_countries: int
    countries: List[CountryRevenueItem] = Field(default_factory=list)


class SeasonalityBucket(BaseModel):
    bucket_index: int
    label: str
    revenue: float
    orders: int
    units_sold: int
    seasonality_index: float


class SeasonalityResponse(BaseModel):
    business_id: int
    has_data: bool
    peak_month: Optional[str] = None
    peak_weekday: Optional[str] = None
    by_month: List[SeasonalityBucket] = Field(default_factory=list)
    by_day_of_week: List[SeasonalityBucket] = Field(default_factory=list)


class CancelledProductItem(BaseModel):
    stock_code: str
    description: str
    cancellation_count: int
    cancelled_units: int
    cancelled_revenue_impact: float


class CancellationTrendPoint(BaseModel):
    period: str
    cancellation_invoices: int
    cancelled_units: int
    cancelled_revenue_impact: float


class CancellationAnalysisResponse(BaseModel):
    business_id: int
    has_data: bool
    total_cancellation_invoices: int
    total_cancellation_rows: int
    cancelled_units: int
    cancelled_revenue_impact: float
    ordinary_orders_count: int
    cancellation_rate_pct: float
    top_cancelled_products: List[CancelledProductItem] = Field(default_factory=list)
    cancellation_trend: List[CancellationTrendPoint] = Field(default_factory=list)


class PeriodHighlight(BaseModel):
    period: str
    revenue: float
    orders: int
    units_sold: int


class BestProductHighlight(BaseModel):
    stock_code: str
    description: str
    revenue: float
    units_sold: int
    revenue_share_pct: float


class UnusualSalesChange(BaseModel):
    period: str
    granularity: str
    revenue: float
    baseline_mean: float
    change_pct: Optional[float] = None
    z_score: Optional[float] = None
    direction: Literal["spike", "drop"]
    reason: str


class SalesTrendInsight(BaseModel):
    direction: Literal["upward", "downward", "stable", "insufficient_data"]
    periods_analyzed: int
    average_period_revenue: float
    latest_growth_pct: Optional[float] = None
    overall_growth_pct: Optional[float] = None
    summary: str


class BusinessInsightsResponse(BaseModel):
    business_id: int
    has_data: bool
    best_month: Optional[PeriodHighlight] = None
    best_day: Optional[PeriodHighlight] = None
    top_revenue_product: Optional[BestProductHighlight] = None
    top_volume_product: Optional[BestProductHighlight] = None
    sales_trend: SalesTrendInsight
    unusual_changes: List[UnusualSalesChange] = Field(default_factory=list)
