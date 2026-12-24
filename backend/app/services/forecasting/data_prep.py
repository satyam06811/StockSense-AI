"""Time-series data preparation: daily aggregation, date completion, lags, and splits."""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sqlalchemy import text
from sqlalchemy.orm import Session

FEATURE_COLUMNS: List[str] = [
    "lag_1",
    "lag_7",
    "lag_14",
    "rolling_mean_7",
    "rolling_mean_14",
    "rolling_std_7",
    "day_of_week",
    "is_weekend",
    "day_of_month",
    "month",
    "week_of_year",
    "day_index",
]

MIN_DAYS_FOR_ML = 14
MIN_DAYS_FOR_XGBOOST = 28
MIN_NON_ZERO_DAYS_FOR_ML = 5


@dataclass
class PreparedForecastData:
    """Container holding continuous daily series, feature matrix, and chronological splits."""

    stock_code: str
    description: str
    daily_df: pd.DataFrame
    feature_df: pd.DataFrame
    train_df: pd.DataFrame
    val_df: pd.DataFrame
    test_df: pd.DataFrame
    missing_dates_filled: int
    active_sale_days: int
    is_sufficient_for_ml: bool
    xgboost_suitable: bool
    insufficiency_reason: Optional[str] = None


def list_forecastable_products(db: Session, business_id: int) -> List[Dict[str, Any]]:
    """Query ordinary sales products with historical day counts for forecasting."""
    sql = text(
        """
        SELECT
            ct.stock_code AS stock_code,
            MAX(COALESCE(p.product_name, ct.description, ct.stock_code)) AS description,
            COUNT(DISTINCT DATE(ct.invoice_date)) AS active_sale_days,
            COALESCE(SUM(ct.quantity), 0) AS total_units_sold,
            ROUND(COALESCE(SUM(ct.quantity * ct.unit_price), 0), 2) AS total_revenue,
            MIN(DATE(ct.invoice_date)) AS min_date,
            MAX(DATE(ct.invoice_date)) AS max_date
        FROM cleaned_transactions ct
        INNER JOIN upload_history uh ON uh.id = ct.upload_id
        LEFT JOIN products p
            ON p.business_id = ct.business_id AND p.sku = ct.stock_code
        WHERE ct.business_id = :business_id
          AND uh.upload_status = 'completed'
          AND ct.record_status = 'ordinary_sale'
          AND ct.is_cancellation = 0
          AND ct.quantity > 0
          AND ct.unit_price > 0
          AND ct.invoice_date IS NOT NULL
          AND ct.stock_code IS NOT NULL
        GROUP BY ct.stock_code
        HAVING SUM(ct.quantity) > 0
        ORDER BY total_units_sold DESC, total_revenue DESC
        LIMIT 200
        """
    )
    rows = [dict(r) for r in db.execute(sql, {"business_id": business_id}).mappings().all()]

    results: List[Dict[str, Any]] = []
    for r in rows:
        min_d = pd.to_datetime(r["min_date"]).date() if r["min_date"] else None
        max_d = pd.to_datetime(r["max_date"]).date() if r["max_date"] else None
        span_days = ((max_d - min_d).days + 1) if (min_d and max_d) else 0
        active_days = int(r["active_sale_days"] or 0)

        results.append(
            {
                "stock_code": r["stock_code"],
                "description": r["description"],
                "active_sale_days": active_days,
                "calendar_span_days": span_days,
                "total_units_sold": int(r["total_units_sold"]),
                "total_revenue": float(r["total_revenue"]),
                "min_date": min_d,
                "max_date": max_d,
                "ml_suitable": span_days >= MIN_DAYS_FOR_ML
                and active_days >= MIN_NON_ZERO_DAYS_FOR_ML,
                "xgboost_suitable": span_days >= MIN_DAYS_FOR_XGBOOST
                and active_days >= MIN_NON_ZERO_DAYS_FOR_ML,
            }
        )
    return results


def fetch_daily_product_sales(
    db: Session, business_id: int, stock_code: str
) -> Tuple[pd.DataFrame, str]:
    """Fetch daily aggregated ordinary sales for a specific SKU."""
    sql = text(
        """
        SELECT
            DATE(ct.invoice_date) AS sale_date,
            COALESCE(SUM(ct.quantity), 0) AS units_sold,
            MAX(COALESCE(p.product_name, ct.description, ct.stock_code)) AS description
        FROM cleaned_transactions ct
        INNER JOIN upload_history uh ON uh.id = ct.upload_id
        LEFT JOIN products p
            ON p.business_id = ct.business_id AND p.sku = ct.stock_code
        WHERE ct.business_id = :business_id
          AND uh.upload_status = 'completed'
          AND ct.record_status = 'ordinary_sale'
          AND ct.is_cancellation = 0
          AND ct.quantity > 0
          AND ct.unit_price > 0
          AND ct.invoice_date IS NOT NULL
          AND ct.stock_code = :stock_code
        GROUP BY DATE(ct.invoice_date)
        ORDER BY sale_date ASC
        """
    )
    rows = [
        dict(r)
        for r in db.execute(
            sql, {"business_id": business_id, "stock_code": stock_code}
        )
        .mappings()
        .all()
    ]
    if not rows:
        return pd.DataFrame(), stock_code

    description = str(rows[-1]["description"] or stock_code)
    df = pd.DataFrame(rows)
    df["sale_date"] = pd.to_datetime(df["sale_date"])
    df["units_sold"] = df["units_sold"].astype(float)
    return df[["sale_date", "units_sold"]], description


def build_features_from_history(
    daily_df: pd.DataFrame, start_date: pd.Timestamp
) -> pd.DataFrame:
    """Create strictly causal lag, rolling, and calendar features (zero future leakage)."""
    df = daily_df.copy().sort_values("sale_date").reset_index(drop=True)
    y = df["units_sold"].astype(float)

    # Strictly causal shifts: shift(1) BEFORE rolling ensures target y[t] never enters features at t
    shifted_1 = y.shift(1)
    df["lag_1"] = shifted_1
    df["lag_7"] = y.shift(7).fillna(shifted_1)
    df["lag_14"] = y.shift(14).fillna(df["lag_7"])

    df["rolling_mean_7"] = shifted_1.rolling(window=7, min_periods=1).mean()
    df["rolling_mean_14"] = shifted_1.rolling(window=14, min_periods=1).mean()
    df["rolling_std_7"] = (
        shifted_1.rolling(window=7, min_periods=1).std().fillna(0.0)
    )

    dt = pd.to_datetime(df["sale_date"])
    df["day_of_week"] = dt.dt.dayofweek.astype(int)
    df["is_weekend"] = (dt.dt.dayofweek >= 5).astype(int)
    df["day_of_month"] = dt.dt.day.astype(int)
    df["month"] = dt.dt.month.astype(int)
    df["week_of_year"] = dt.dt.isocalendar().week.astype(int)
    df["day_index"] = (dt - start_date).dt.days.astype(int)

    return df


def prepare_product_forecast_data(
    db: Session, business_id: int, stock_code: str
) -> PreparedForecastData:
    """Aggregate daily SKU sales, fill missing dates, engineer features, and split chronologically."""
    raw_daily, description = fetch_daily_product_sales(db, business_id, stock_code)
    if raw_daily.empty:
        empty = pd.DataFrame()
        return PreparedForecastData(
            stock_code=stock_code,
            description=description,
            daily_df=empty,
            feature_df=empty,
            train_df=empty,
            val_df=empty,
            test_df=empty,
            missing_dates_filled=0,
            active_sale_days=0,
            is_sufficient_for_ml=False,
            xgboost_suitable=False,
            insufficiency_reason="No verified ordinary sales records found for this product.",
        )

    active_sale_days = int(len(raw_daily))
    min_dt = raw_daily["sale_date"].min()
    max_dt = raw_daily["sale_date"].max()

    full_dates = pd.date_range(start=min_dt, end=max_dt, freq="D")
    continuous = (
        raw_daily.set_index("sale_date")
        .reindex(full_dates)
        .rename_axis("sale_date")
        .reset_index()
    )
    missing_dates_filled = int(continuous["units_sold"].isna().sum())
    continuous["units_sold"] = continuous["units_sold"].fillna(0.0).astype(float)

    total_days = int(len(continuous))
    feat_all = build_features_from_history(continuous, start_date=min_dt)

    # Drop warm-up prefix without leaking future values backward
    warmup = 7 if total_days >= 30 else 1
    feature_df = feat_all.iloc[warmup:].reset_index(drop=True)

    if total_days < MIN_DAYS_FOR_ML or active_sale_days < MIN_NON_ZERO_DAYS_FOR_ML:
        return PreparedForecastData(
            stock_code=stock_code,
            description=description,
            daily_df=continuous,
            feature_df=feature_df,
            train_df=feature_df,
            val_df=pd.DataFrame(),
            test_df=pd.DataFrame(),
            missing_dates_filled=missing_dates_filled,
            active_sale_days=active_sale_days,
            is_sufficient_for_ml=False,
            xgboost_suitable=False,
            insufficiency_reason=(
                f"Insufficient historical depth ({total_days} calendar days, {active_sale_days} active sale days). "
                f"At least {MIN_DAYS_FOR_ML} calendar days and {MIN_NON_ZERO_DAYS_FOR_ML} active sale days "
                "are required for chronological train-validation-test splitting."
            ),
        )

    # Strict chronological 70% Train / 15% Validation / 15% Test split (no shuffling)
    n = len(feature_df)
    train_end = max(5, int(np.floor(n * 0.70)))
    val_end = max(train_end + 1, int(np.floor(n * 0.85)))
    if val_end >= n:
        val_end = n - 1
        train_end = min(train_end, val_end - 1)

    train_df = feature_df.iloc[:train_end].copy()
    val_df = feature_df.iloc[train_end:val_end].copy()
    test_df = feature_df.iloc[val_end:].copy()

    train_non_zero = int((train_df["units_sold"] > 0).sum())
    train_var = float(np.var(train_df["units_sold"].to_numpy(dtype=float)))
    xgb_ok = (
        total_days >= MIN_DAYS_FOR_XGBOOST
        and len(train_df) >= 15
        and train_non_zero >= 5
        and train_var > 0.0
    )

    return PreparedForecastData(
        stock_code=stock_code,
        description=description,
        daily_df=continuous,
        feature_df=feature_df,
        train_df=train_df,
        val_df=val_df,
        test_df=test_df,
        missing_dates_filled=missing_dates_filled,
        active_sale_days=active_sale_days,
        is_sufficient_for_ml=True,
        xgboost_suitable=xgb_ok,
        insufficiency_reason=None,
    )
