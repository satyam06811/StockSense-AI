"""Protected Customer Intelligence & K-Means Segmentation API endpoints."""

from datetime import date
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_owned_business
from app.models.business import Business
from app.schemas.customer_intelligence import (
    CustomerIntelligenceOverviewResponse,
    CustomerListResponse,
)
from app.services.analytics import AnalyticsFilters, InvalidFilterError
from app.services.customer_intelligence import (
    export_customer_rfm_csv,
    get_customer_intelligence_overview,
    get_customer_rfm_list,
)

router = APIRouter()


def _build_customer_filters(
    business: Business,
    start_date: Optional[date],
    end_date: Optional[date],
    country: Optional[str],
) -> AnalyticsFilters:
    """Validate date bounds and construct business-scoped filters."""
    try:
        return AnalyticsFilters(
            business_id=business.id,
            start_date=start_date,
            end_date=end_date,
            country=country,
        ).validate()
    except InvalidFilterError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@router.get(
    "/overview",
    response_model=CustomerIntelligenceOverviewResponse,
    summary="Get RFM overview, K-Means segmentation, model evaluation, and insights",
)
def read_customer_overview(
    n_clusters: Optional[int] = Query(default=None, ge=2, le=6),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    country: Optional[str] = Query(default=None),
    business: Business = Depends(get_owned_business),
    db: Session = Depends(get_db),
) -> CustomerIntelligenceOverviewResponse:
    """Run RFM scoring and K-Means clustering for identified customers."""
    filters = _build_customer_filters(business, start_date, end_date, country)
    payload = get_customer_intelligence_overview(db, filters, n_clusters=n_clusters)
    return CustomerIntelligenceOverviewResponse(**payload)


@router.get(
    "/list",
    response_model=CustomerListResponse,
    summary="List paginated, searchable, filterable customer RFM & segment profiles",
)
def read_customer_list(
    n_clusters: Optional[int] = Query(default=None, ge=2, le=6),
    segment: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    high_value_only: bool = Query(default=False),
    sort_by: Literal[
        "customer_id",
        "recency_days",
        "frequency",
        "monetary",
        "avg_order_value",
        "rfm_total",
        "segment_name",
    ] = Query(default="monetary"),
    sort_dir: Literal["asc", "desc"] = Query(default="desc"),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    country: Optional[str] = Query(default=None),
    business: Business = Depends(get_owned_business),
    db: Session = Depends(get_db),
) -> CustomerListResponse:
    """Retrieve searchable customer-level RFM scores and assigned segments."""
    filters = _build_customer_filters(business, start_date, end_date, country)
    payload = get_customer_rfm_list(
        db,
        filters,
        n_clusters=n_clusters,
        segment=segment,
        search=search,
        high_value_only=high_value_only,
        sort_by=sort_by,
        sort_dir=sort_dir,
        limit=limit,
        offset=offset,
    )
    return CustomerListResponse(**payload)


@router.get(
    "/export",
    summary="Download customer RFM and segment assignments as CSV",
)
def export_customer_segments(
    n_clusters: Optional[int] = Query(default=None, ge=2, le=6),
    segment: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    high_value_only: bool = Query(default=False),
    sort_by: str = Query(default="monetary"),
    sort_dir: Literal["asc", "desc"] = Query(default="desc"),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    country: Optional[str] = Query(default=None),
    business: Business = Depends(get_owned_business),
    db: Session = Depends(get_db),
) -> Response:
    """Export filtered customer intelligence table as a downloadable CSV file."""
    filters = _build_customer_filters(business, start_date, end_date, country)
    csv_bytes = export_customer_rfm_csv(
        db,
        filters,
        n_clusters=n_clusters,
        segment=segment,
        search=search,
        high_value_only=high_value_only,
        sort_by=sort_by,
        sort_dir=sort_dir,
    )
    return Response(
        content=csv_bytes,
        media_type="text/csv",
        headers={
            "Content-Disposition": (
                f'attachment; filename="stocksense_customers_business_{business.id}.csv"'
            )
        },
    )
