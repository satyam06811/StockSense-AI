"""Pydantic schemas for Phase 6 Customer Intelligence, RFM, and K-Means Segmentation."""

from datetime import date
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class AnonymousCustomerSummary(BaseModel):
    """Separately tracked transactions missing a valid CustomerID."""

    anonymous_orders: int
    anonymous_transactions: int
    anonymous_units: int
    anonymous_revenue: float
    anonymous_revenue_share_pct: float
    note: str


class RepeatPurchaseBehaviour(BaseModel):
    """Repeat vs. one-time purchasing metrics across identified customers."""

    one_time_buyers: int
    repeat_buyers: int
    repeat_purchase_rate_pct: float
    avg_orders_per_customer: float


class RfmOverviewKpis(BaseModel):
    """High-level RFM summary across identified customers."""

    identified_customers: int
    identified_orders: int
    identified_revenue: float
    avg_customer_value: float
    median_customer_value: float
    avg_recency_days: float
    avg_frequency: float
    high_value_customers_count: int
    high_value_revenue_share_pct: float


class CandidateClusterEval(BaseModel):
    """Evaluation metrics for a candidate k value in K-Means."""

    k: int
    silhouette_score: Optional[float] = None
    calinski_harabasz_score: Optional[float] = None
    davies_bouldin_score: Optional[float] = None
    inertia: float


class ClusteringEvaluation(BaseModel):
    """K-Means model evaluation report."""

    method: str
    selected_k: int
    silhouette_score: Optional[float] = None
    calinski_harabasz_score: Optional[float] = None
    davies_bouldin_score: Optional[float] = None
    inertia: Optional[float] = None
    evaluation_note: str
    candidates: List[CandidateClusterEval] = Field(default_factory=list)


class SegmentSummary(BaseModel):
    """Interpreted business segment profile derived from K-Means centroids."""

    cluster_id: int
    segment_name: str
    description: str
    interpretation_rationale: str
    customer_count: int
    customer_share_pct: float
    total_revenue: float
    revenue_share_pct: float
    avg_recency_days: float
    avg_frequency: float
    avg_monetary: float
    avg_r_score: float
    avg_f_score: float
    avg_m_score: float


class CustomerRfmRecord(BaseModel):
    """Customer-level RFM scores, segment assignment, and high-value flag."""

    customer_id: str
    country: Optional[str] = None
    recency_days: int
    frequency: int
    monetary: float
    avg_order_value: float
    total_units: int
    first_purchase_date: Optional[date] = None
    last_purchase_date: Optional[date] = None
    r_score: int
    f_score: int
    m_score: int
    rfm_score: str
    rfm_total: int
    cluster_id: int
    segment_name: str
    is_high_value: bool


class CustomerIntelligenceOverviewResponse(BaseModel):
    """Complete Customer Intelligence overview payload."""

    business_id: int
    has_data: bool
    has_identified_customers: bool
    reference_date: Optional[date] = None
    rfm_overview: RfmOverviewKpis
    repeat_behaviour: RepeatPurchaseBehaviour
    anonymous_summary: AnonymousCustomerSummary
    model_evaluation: ClusteringEvaluation
    segments: List[SegmentSummary] = Field(default_factory=list)
    high_value_customers: List[CustomerRfmRecord] = Field(default_factory=list)


class CustomerListResponse(BaseModel):
    """Paginated, filterable customer RFM & segment table."""

    business_id: int
    has_identified_customers: bool
    total_count: int
    limit: int
    offset: int
    available_segments: List[str] = Field(default_factory=list)
    customers: List[CustomerRfmRecord] = Field(default_factory=list)
