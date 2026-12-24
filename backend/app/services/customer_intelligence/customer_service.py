"""Customer Intelligence orchestration service for RFM, K-Means, and insights."""

import io
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.services.analytics.filters import AnalyticsFilters
from app.services.customer_intelligence.rfm_engine import (
    fetch_customer_rfm_and_anonymous_stats,
)
from app.services.customer_intelligence.segmentation_engine import (
    segment_customers_kmeans,
)


def _format_customer_record(row: pd.Series) -> Dict[str, Any]:
    """Convert a DataFrame row into a CustomerRfmRecord dict."""
    return {
        "customer_id": str(row["customer_id"]),
        "country": row["country"],
        "recency_days": int(row["recency_days"]),
        "frequency": int(row["frequency"]),
        "monetary": round(float(row["monetary"]), 2),
        "avg_order_value": round(float(row["avg_order_value"]), 2),
        "total_units": int(row["total_units"]),
        "first_purchase_date": row["first_purchase_date"],
        "last_purchase_date": row["last_purchase_date"],
        "r_score": int(row["r_score"]),
        "f_score": int(row["f_score"]),
        "m_score": int(row["m_score"]),
        "rfm_score": str(row["rfm_score"]),
        "rfm_total": int(row["rfm_total"]),
        "cluster_id": int(row["cluster_id"]),
        "segment_name": str(row["segment_name"]),
        "is_high_value": bool(row["is_high_value"]),
    }


def _tag_high_value_customers(df: pd.DataFrame) -> pd.DataFrame:
    """Identify high-value customers (top 20% by monetary spend or Champions)."""
    if df.empty:
        df["is_high_value"] = pd.Series(dtype=bool)
        return df

    threshold = float(np.quantile(df["monetary"].to_numpy(dtype=float), 0.80))
    df["is_high_value"] = (df["monetary"] >= threshold) | (
        df["segment_name"] == "Champions"
    )
    return df


def _build_anonymous_summary(
    anon_row: Dict[str, Any], identified_revenue: float
) -> Dict[str, Any]:
    """Build separated summary for transactions lacking a CustomerID."""
    anon_orders = int(anon_row.get("anonymous_orders") or 0)
    anon_tx = int(anon_row.get("anonymous_transactions") or 0)
    anon_units = int(anon_row.get("anonymous_units") or 0)
    anon_rev = round(float(anon_row.get("anonymous_revenue") or 0.0), 2)
    total_rev = identified_revenue + anon_rev
    share = round((anon_rev / total_rev) * 100.0, 2) if total_rev > 0 else 0.0

    return {
        "anonymous_orders": anon_orders,
        "anonymous_transactions": anon_tx,
        "anonymous_units": anon_units,
        "anonymous_revenue": anon_rev,
        "anonymous_revenue_share_pct": share,
        "note": (
            "Transactions with missing CustomerID (labeled GUEST) are excluded from "
            "RFM and K-Means clustering because individual buyers cannot be identified."
        ),
    }


def _compute_segmented_customers(
    db: Session, filters: AnalyticsFilters, n_clusters: Optional[int]
) -> tuple[pd.DataFrame, Dict[str, Any], List[Dict[str, Any]], Dict[str, Any], Any]:
    """Shared pipeline fetching RFM, running K-Means, and tagging high-value buyers."""
    rfm_df, anon_row, ref_date = fetch_customer_rfm_and_anonymous_stats(db, filters)
    segmented_df, evaluation, segment_summaries = segment_customers_kmeans(
        rfm_df, requested_k=n_clusters
    )
    segmented_df = _tag_high_value_customers(segmented_df)
    return segmented_df, evaluation, segment_summaries, anon_row, ref_date


def get_customer_intelligence_overview(
    db: Session,
    filters: AnalyticsFilters,
    n_clusters: Optional[int] = None,
) -> Dict[str, Any]:
    """Return RFM overview, model evaluation, segment insights, and high-value buyers."""
    df, evaluation, segments, anon_row, ref_date = _compute_segmented_customers(
        db, filters, n_clusters
    )

    identified_revenue = round(float(df["monetary"].sum()), 2) if not df.empty else 0.0
    anon_summary = _build_anonymous_summary(anon_row, identified_revenue)
    has_data = (not df.empty) or anon_summary["anonymous_transactions"] > 0

    if df.empty:
        return {
            "business_id": filters.business_id,
            "has_data": has_data,
            "has_identified_customers": False,
            "reference_date": ref_date,
            "rfm_overview": {
                "identified_customers": 0,
                "identified_orders": 0,
                "identified_revenue": 0.0,
                "avg_customer_value": 0.0,
                "median_customer_value": 0.0,
                "avg_recency_days": 0.0,
                "avg_frequency": 0.0,
                "high_value_customers_count": 0,
                "high_value_revenue_share_pct": 0.0,
            },
            "repeat_behaviour": {
                "one_time_buyers": 0,
                "repeat_buyers": 0,
                "repeat_purchase_rate_pct": 0.0,
                "avg_orders_per_customer": 0.0,
            },
            "anonymous_summary": anon_summary,
            "model_evaluation": evaluation,
            "segments": [],
            "high_value_customers": [],
        }

    total_customers = int(len(df))
    total_orders = int(df["frequency"].sum())
    avg_val = round(float(df["monetary"].mean()), 2)
    med_val = round(float(df["monetary"].median()), 2)
    avg_rec = round(float(df["recency_days"].mean()), 1)
    avg_freq = round(float(df["frequency"].mean()), 2)

    repeat_buyers = int((df["frequency"] > 1).sum())
    one_time_buyers = total_customers - repeat_buyers
    repeat_rate = round((repeat_buyers / total_customers) * 100.0, 2)

    hv_df = df.loc[df["is_high_value"]].sort_values(
        by=["monetary", "frequency"], ascending=[False, False]
    )
    hv_rev = float(hv_df["monetary"].sum())
    hv_share = (
        round((hv_rev / identified_revenue) * 100.0, 2)
        if identified_revenue > 0
        else 0.0
    )

    return {
        "business_id": filters.business_id,
        "has_data": True,
        "has_identified_customers": True,
        "reference_date": ref_date,
        "rfm_overview": {
            "identified_customers": total_customers,
            "identified_orders": total_orders,
            "identified_revenue": identified_revenue,
            "avg_customer_value": avg_val,
            "median_customer_value": med_val,
            "avg_recency_days": avg_rec,
            "avg_frequency": avg_freq,
            "high_value_customers_count": int(len(hv_df)),
            "high_value_revenue_share_pct": hv_share,
        },
        "repeat_behaviour": {
            "one_time_buyers": one_time_buyers,
            "repeat_buyers": repeat_buyers,
            "repeat_purchase_rate_pct": repeat_rate,
            "avg_orders_per_customer": avg_freq,
        },
        "anonymous_summary": anon_summary,
        "model_evaluation": evaluation,
        "segments": segments,
        "high_value_customers": [
            _format_customer_record(row) for _, row in hv_df.head(15).iterrows()
        ],
    }


def _filter_and_sort_customers(
    df: pd.DataFrame,
    segment: Optional[str],
    search: Optional[str],
    high_value_only: bool,
    sort_by: str,
    sort_dir: str,
) -> pd.DataFrame:
    """Apply segment, search, high-value filter, and deterministic sorting."""
    if df.empty:
        return df

    filtered = df
    if segment:
        filtered = filtered.loc[filtered["segment_name"] == segment]
    if high_value_only:
        filtered = filtered.loc[filtered["is_high_value"]]
    if search:
        q = search.strip().lower()
        filtered = filtered.loc[
            filtered["customer_id"].astype(str).str.lower().str.contains(q, regex=False)
            | filtered["country"].fillna("").astype(str).str.lower().str.contains(q, regex=False)
            | filtered["segment_name"].astype(str).str.lower().str.contains(q, regex=False)
        ]

    allowed_sort_cols = {
        "customer_id",
        "recency_days",
        "frequency",
        "monetary",
        "avg_order_value",
        "rfm_total",
        "segment_name",
    }
    sort_col = sort_by if sort_by in allowed_sort_cols else "monetary"
    ascending = sort_dir.lower() == "asc"

    return filtered.sort_values(by=[sort_col, "customer_id"], ascending=[ascending, True])


def get_customer_rfm_list(
    db: Session,
    filters: AnalyticsFilters,
    *,
    n_clusters: Optional[int] = None,
    segment: Optional[str] = None,
    search: Optional[str] = None,
    high_value_only: bool = False,
    sort_by: str = "monetary",
    sort_dir: str = "desc",
    limit: int = 25,
    offset: int = 0,
) -> Dict[str, Any]:
    """Return paginated, filtered, and sorted customer RFM records."""
    df, _, segments, _, _ = _compute_segmented_customers(db, filters, n_clusters)
    if df.empty:
        return {
            "business_id": filters.business_id,
            "has_identified_customers": False,
            "total_count": 0,
            "limit": limit,
            "offset": offset,
            "available_segments": [],
            "customers": [],
        }

    available_segments = [s["segment_name"] for s in segments]
    filtered = _filter_and_sort_customers(
        df, segment, search, high_value_only, sort_by, sort_dir
    )
    total_count = int(len(filtered))
    page_df = filtered.iloc[offset : offset + limit]

    return {
        "business_id": filters.business_id,
        "has_identified_customers": True,
        "total_count": total_count,
        "limit": limit,
        "offset": offset,
        "available_segments": available_segments,
        "customers": [_format_customer_record(row) for _, row in page_df.iterrows()],
    }


def export_customer_rfm_csv(
    db: Session,
    filters: AnalyticsFilters,
    *,
    n_clusters: Optional[int] = None,
    segment: Optional[str] = None,
    search: Optional[str] = None,
    high_value_only: bool = False,
    sort_by: str = "monetary",
    sort_dir: str = "desc",
) -> bytes:
    """Export filtered customer RFM & segment rows as UTF-8 CSV bytes."""
    df, _, _, _, _ = _compute_segmented_customers(db, filters, n_clusters)
    if df.empty:
        empty_cols = [
            "customer_id",
            "country",
            "recency_days",
            "frequency",
            "monetary",
            "avg_order_value",
            "total_units",
            "r_score",
            "f_score",
            "m_score",
            "rfm_score",
            "rfm_total",
            "cluster_id",
            "segment_name",
            "is_high_value",
        ]
        buf = io.StringIO()
        pd.DataFrame(columns=empty_cols).to_csv(buf, index=False)
        return buf.getvalue().encode("utf-8")

    filtered = _filter_and_sort_customers(
        df, segment, search, high_value_only, sort_by, sort_dir
    )
    export_cols = [
        "customer_id",
        "country",
        "recency_days",
        "frequency",
        "monetary",
        "avg_order_value",
        "total_units",
        "first_purchase_date",
        "last_purchase_date",
        "r_score",
        "f_score",
        "m_score",
        "rfm_score",
        "rfm_total",
        "cluster_id",
        "segment_name",
        "is_high_value",
    ]
    buf = io.StringIO()
    filtered[export_cols].to_csv(buf, index=False)
    return buf.getvalue().encode("utf-8")
