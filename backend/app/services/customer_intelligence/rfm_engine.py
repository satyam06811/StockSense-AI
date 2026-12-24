"""RFM (Recency, Frequency, Monetary) extraction and scoring for identified customers."""

from datetime import date, timedelta
from typing import Any, Dict, Optional, Tuple

import numpy as np
import pandas as pd
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services.analytics.filters import AnalyticsFilters, build_common_where


def _assign_quintile_scores(
    series: pd.Series, *, ascending_is_better: bool
) -> pd.Series:
    """Assign deterministic 1-5 scores using percentile ranks (safe for ties/small N)."""
    n = len(series)
    if n == 0:
        return pd.Series(dtype=int)
    if series.nunique() == 1:
        return pd.Series(np.full(n, 3, dtype=int), index=series.index)

    # rank(pct=True) produces values in (0, 1]; invert when lower raw value is better
    pct = series.rank(method="average", ascending=not ascending_is_better, pct=True)
    # Map (0, 1] -> {1, 2, 3, 4, 5}
    scores = np.ceil(pct * 5.0).astype(int).clip(1, 5)
    return scores


def fetch_customer_rfm_and_anonymous_stats(
    db: Session, filters: AnalyticsFilters
) -> Tuple[pd.DataFrame, Dict[str, Any], Optional[date]]:
    """Query ordinary sales separately for identified customers and anonymous/guest rows.

    Anonymous transactions (missing CustomerID or 'GUEST') are NEVER merged into
    customer RFM profiles; they are returned as an aggregate anonymous summary.
    """
    where_sql, params = build_common_where(filters, ordinary_only=True)

    # 1. Anonymous / Guest transactions summary
    anon_sql = text(
        f"""
        SELECT
            COUNT(DISTINCT ct.invoice_no) AS anonymous_orders,
            COUNT(*) AS anonymous_transactions,
            COALESCE(SUM(ct.quantity), 0) AS anonymous_units,
            COALESCE(SUM(ct.quantity * ct.unit_price), 0) AS anonymous_revenue
        FROM cleaned_transactions ct
        INNER JOIN upload_history uh ON uh.id = ct.upload_id
        WHERE {where_sql}
          AND (
              ct.is_missing_customer_id = 1
              OR ct.customer_id IS NULL
              OR ct.customer_id = 'GUEST'
          )
        """
    )
    anon_row = dict(db.execute(anon_sql, params).mappings().first() or {})

    # 2. Identified customer aggregates + overall reference max date
    ref_sql = text(
        f"""
        SELECT MAX(DATE(ct.invoice_date)) AS max_invoice_date
        FROM cleaned_transactions ct
        INNER JOIN upload_history uh ON uh.id = ct.upload_id
        WHERE {where_sql}
        """
    )
    max_date_raw = db.execute(ref_sql, params).scalar()

    cust_sql = text(
        f"""
        SELECT
            ct.customer_id AS customer_id,
            MAX(COALESCE(ct.country, 'Unspecified')) AS country,
            COUNT(DISTINCT ct.invoice_no) AS frequency,
            COALESCE(SUM(ct.quantity), 0) AS total_units,
            COALESCE(SUM(ct.quantity * ct.unit_price), 0) AS monetary,
            MIN(DATE(ct.invoice_date)) AS first_purchase_date,
            MAX(DATE(ct.invoice_date)) AS last_purchase_date
        FROM cleaned_transactions ct
        INNER JOIN upload_history uh ON uh.id = ct.upload_id
        WHERE {where_sql}
          AND ct.is_missing_customer_id = 0
          AND ct.customer_id IS NOT NULL
          AND ct.customer_id != 'GUEST'
        GROUP BY ct.customer_id
        HAVING COUNT(DISTINCT ct.invoice_no) >= 1
           AND SUM(ct.quantity * ct.unit_price) > 0
        ORDER BY monetary DESC, frequency DESC
        """
    )
    cust_rows = [dict(r) for r in db.execute(cust_sql, params).mappings().all()]

    if max_date_raw is None:
        reference_date = None
    elif isinstance(max_date_raw, date):
        reference_date = max_date_raw + timedelta(days=1)
    else:
        reference_date = date.fromisoformat(str(max_date_raw)[:10]) + timedelta(days=1)

    if not cust_rows or reference_date is None:
        return pd.DataFrame(), anon_row, reference_date

    df = pd.DataFrame(cust_rows)
    df["frequency"] = df["frequency"].astype(int)
    df["total_units"] = df["total_units"].astype(int)
    df["monetary"] = df["monetary"].astype(float).round(2)
    df["avg_order_value"] = (df["monetary"] / df["frequency"]).round(2)

    df["first_purchase_date"] = pd.to_datetime(df["first_purchase_date"]).dt.date
    df["last_purchase_date"] = pd.to_datetime(df["last_purchase_date"]).dt.date
    df["recency_days"] = df["last_purchase_date"].apply(
        lambda d: max(1, (reference_date - d).days)
    )

    # Assign 1-5 RFM scores (5 = best recency/frequency/monetary)
    df["r_score"] = _assign_quintile_scores(df["recency_days"], ascending_is_better=True)
    df["f_score"] = _assign_quintile_scores(df["frequency"], ascending_is_better=False)
    df["m_score"] = _assign_quintile_scores(df["monetary"], ascending_is_better=False)
    df["rfm_score"] = (
        df["r_score"].astype(str)
        + df["f_score"].astype(str)
        + df["m_score"].astype(str)
    )
    df["rfm_total"] = df["r_score"] + df["f_score"] + df["m_score"]

    return df, anon_row, reference_date
