"""Protected Sales Analytics API endpoints backed by the SQL Analytics Engine."""

from datetime import date
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_owned_business
from app.models.business import Business
from app.schemas.analytics import (
    AnalyticsFilterOptionsResponse,
    BusinessInsightsResponse,
    CancellationAnalysisResponse,
    CountryAnalyticsResponse,
    ProductAnalyticsResponse,
    SalesSummaryResponse,
    SalesTrendsResponse,
    SeasonalityResponse,
)
from app.services.analytics import (
    AnalyticsFilters,
    InvalidFilterError,
    export_sales_report_csv,
    get_business_insights,
    get_cancellation_analytics,
    get_country_analytics,
    get_filter_options,
    get_product_analytics,
    get_sales_summary,
    get_sales_trends,
    get_seasonality_analytics,
)

router = APIRouter()


def _build_filters(
    business: Business,
    start_date: Optional[date],
    end_date: Optional[date],
    stock_code: Optional[str],
    country: Optional[str],
) -> AnalyticsFilters:
    """Create and validate AnalyticsFilters, raising HTTP 400 on invalid ranges."""
    try:
        return AnalyticsFilters(
            business_id=business.id,
            start_date=start_date,
            end_date=end_date,
            stock_code=stock_code,
            country=country,
        ).validate()
    except InvalidFilterError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@router.get(
    "/filters",
    response_model=AnalyticsFilterOptionsResponse,
    summary="List available date bounds, products, and countries for analytics filtering",
)
def read_filter_options(
    business: Business = Depends(get_owned_business),
    db: Session = Depends(get_db),
) -> AnalyticsFilterOptionsResponse:
    """Return available products, countries, and min/max dates for the business."""
    return AnalyticsFilterOptionsResponse(**get_filter_options(db, business.id))


@router.get(
    "/summary",
    response_model=SalesSummaryResponse,
    summary="Get core sales KPIs (Revenue, Orders, Units, Products, Customers, AOV, Growth)",
)
def read_sales_summary(
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    stock_code: Optional[str] = Query(default=None),
    country: Optional[str] = Query(default=None),
    business: Business = Depends(get_owned_business),
    db: Session = Depends(get_db),
) -> SalesSummaryResponse:
    """Compute core revenue and volume KPIs excluding cancellation transactions."""
    filters = _build_filters(business, start_date, end_date, stock_code, country)
    return SalesSummaryResponse(**get_sales_summary(db, filters))


@router.get(
    "/trends",
    response_model=SalesTrendsResponse,
    summary="Get daily, weekly, monthly, or yearly sales trends and revenue growth",
)
def read_sales_trends(
    granularity: Literal["daily", "weekly", "monthly", "yearly"] = Query(
        default="monthly"
    ),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    stock_code: Optional[str] = Query(default=None),
    country: Optional[str] = Query(default=None),
    business: Business = Depends(get_owned_business),
    db: Session = Depends(get_db),
) -> SalesTrendsResponse:
    """Aggregate ordinary sales over time with SQL LAG() period-over-period growth."""
    filters = _build_filters(business, start_date, end_date, stock_code, country)
    return SalesTrendsResponse(**get_sales_trends(db, filters, granularity=granularity))


@router.get(
    "/products",
    response_model=ProductAnalyticsResponse,
    summary="Get top selling, least selling, and product-wise revenue breakdown",
)
def read_product_analytics(
    limit: int = Query(default=10, ge=1, le=50),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    stock_code: Optional[str] = Query(default=None),
    country: Optional[str] = Query(default=None),
    business: Business = Depends(get_owned_business),
    db: Session = Depends(get_db),
) -> ProductAnalyticsResponse:
    """Rank products by units sold and revenue with revenue share percentages."""
    filters = _build_filters(business, start_date, end_date, stock_code, country)
    return ProductAnalyticsResponse(**get_product_analytics(db, filters, limit=limit))


@router.get(
    "/countries",
    response_model=CountryAnalyticsResponse,
    summary="Get country-wise revenue breakdown",
)
def read_country_analytics(
    limit: int = Query(default=20, ge=1, le=100),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    stock_code: Optional[str] = Query(default=None),
    country: Optional[str] = Query(default=None),
    business: Business = Depends(get_owned_business),
    db: Session = Depends(get_db),
) -> CountryAnalyticsResponse:
    """Aggregate ordinary sales revenue and order volume by country."""
    filters = _build_filters(business, start_date, end_date, stock_code, country)
    return CountryAnalyticsResponse(**get_country_analytics(db, filters, limit=limit))


@router.get(
    "/seasonality",
    response_model=SeasonalityResponse,
    summary="Get monthly and day-of-week sales seasonality patterns",
)
def read_seasonality_analytics(
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    stock_code: Optional[str] = Query(default=None),
    country: Optional[str] = Query(default=None),
    business: Business = Depends(get_owned_business),
    db: Session = Depends(get_db),
) -> SeasonalityResponse:
    """Compute calendar month and weekday sales seasonality indices."""
    filters = _build_filters(business, start_date, end_date, stock_code, country)
    return SeasonalityResponse(**get_seasonality_analytics(db, filters))


@router.get(
    "/cancellations",
    response_model=CancellationAnalysisResponse,
    summary="Get dedicated cancellation invoice analysis (excluded from ordinary sales)",
)
def read_cancellation_analytics(
    limit: int = Query(default=10, ge=1, le=50),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    stock_code: Optional[str] = Query(default=None),
    country: Optional[str] = Query(default=None),
    business: Business = Depends(get_owned_business),
    db: Session = Depends(get_db),
) -> CancellationAnalysisResponse:
    """Analyze cancellation invoices, units, revenue impact, and cancellation rate."""
    filters = _build_filters(business, start_date, end_date, stock_code, country)
    return CancellationAnalysisResponse(
        **get_cancellation_analytics(db, filters, limit=limit)
    )


@router.get(
    "/insights",
    response_model=BusinessInsightsResponse,
    summary="Get data-driven business insights and unusual sales change detection",
)
def read_business_insights(
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    stock_code: Optional[str] = Query(default=None),
    country: Optional[str] = Query(default=None),
    business: Business = Depends(get_owned_business),
    db: Session = Depends(get_db),
) -> BusinessInsightsResponse:
    """Return best sales period, best products, trend direction, and anomalies."""
    filters = _build_filters(business, start_date, end_date, stock_code, country)
    return BusinessInsightsResponse(**get_business_insights(db, filters))


@router.get(
    "/export",
    summary="Export product sales performance report as CSV",
)
def export_sales_report(
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    stock_code: Optional[str] = Query(default=None),
    country: Optional[str] = Query(default=None),
    business: Business = Depends(get_owned_business),
    db: Session = Depends(get_db),
) -> Response:
    """Download ordinary sales product performance report as CSV."""
    filters = _build_filters(business, start_date, end_date, stock_code, country)
    csv_bytes = export_sales_report_csv(db, filters)
    return Response(
        content=csv_bytes,
        media_type="text/csv",
        headers={
            "Content-Disposition": (
                f'attachment; filename="stocksense_sales_business_{business.id}.csv"'
            )
        },
    )
