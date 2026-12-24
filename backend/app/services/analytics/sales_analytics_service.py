"""Reusable Sales Analytics service layer combining SQL aggregations with Pandas."""

import io
from datetime import date
from typing import Any, Dict, Optional

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.services.analytics.filters import AnalyticsFilters
from app.services.analytics.sql_queries import (
    query_cancellation_analysis,
    query_country_revenue,
    query_filter_options,
    query_kpi_summary,
    query_product_performance,
    query_sales_trends,
    query_seasonality,
)

MONTH_NAMES = {
    1: "Jan",
    2: "Feb",
    3: "Mar",
    4: "Apr",
    5: "May",
    6: "Jun",
    7: "Jul",
    8: "Aug",
    9: "Sep",
    10: "Oct",
    11: "Nov",
    12: "Dec",
}

WEEKDAY_NAMES = {
    0: "Monday",
    1: "Tuesday",
    2: "Wednesday",
    3: "Thursday",
    4: "Friday",
    5: "Saturday",
    6: "Sunday",
}


def _parse_date(val: Any) -> Optional[date]:
    """Convert SQL date or ISO string into Python date."""
    if val is None:
        return None
    if isinstance(val, date):
        return val
    return date.fromisoformat(str(val)[:10])


def _to_float(val: Any, decimals: int = 2) -> float:
    """Safely convert numeric SQL output to rounded float."""
    if val is None:
        return 0.0
    return round(float(val), decimals)


def get_filter_options(db: Session, business_id: int) -> Dict[str, Any]:
    """Return available products, countries, and date bounds for the business."""
    raw = query_filter_options(db, business_id)
    min_d = _parse_date(raw.get("min_date"))
    max_d = _parse_date(raw.get("max_date"))
    return {
        "business_id": business_id,
        "has_data": min_d is not None,
        "date_bounds": {"min_date": min_d, "max_date": max_d},
        "products": raw.get("products", []),
        "countries": raw.get("countries", []),
    }


def get_sales_summary(db: Session, filters: AnalyticsFilters) -> Dict[str, Any]:
    """Return core KPI summary, AOV, and revenue growth figures."""
    raw = query_kpi_summary(db, filters)
    total_revenue = _to_float(raw.get("total_revenue"), 2)
    total_orders = int(raw.get("total_orders") or 0)
    total_units = int(raw.get("total_units_sold") or 0)
    unique_products = int(raw.get("unique_products") or 0)
    unique_customers = int(raw.get("unique_customers") or 0)
    guest_orders = int(raw.get("guest_orders") or 0)
    aov = round(total_revenue / total_orders, 2) if total_orders > 0 else 0.0

    # Compute period-over-period revenue growth from monthly SQL trend
    monthly_series = query_sales_trends(db, filters, granularity="monthly")
    latest_growth: Optional[float] = None
    overall_growth: Optional[float] = None

    if len(monthly_series) >= 2:
        df_trend = pd.DataFrame(monthly_series)
        revenues = pd.to_numeric(df_trend["revenue"], errors="coerce").to_numpy(dtype=float)
        if len(revenues) >= 2 and revenues[-2] > 0:
            latest_growth = round(((revenues[-1] - revenues[-2]) / revenues[-2]) * 100.0, 2)
        if len(revenues) >= 2 and revenues[0] > 0:
            overall_growth = round(((revenues[-1] - revenues[0]) / revenues[0]) * 100.0, 2)

    return {
        "business_id": filters.business_id,
        "has_data": total_orders > 0,
        "revenue_definition": (
            "SUM(Quantity * UnitPrice) across verified ordinary_sale records "
            "(Quantity > 0, UnitPrice > 0) from completed uploads."
        ),
        "cancellation_policy": (
            "All cancellation invoices (C-prefix / is_cancellation=true) and "
            "quarantined/duplicate rows are strictly excluded."
        ),
        "kpis": {
            "total_revenue": total_revenue,
            "total_orders": total_orders,
            "total_units_sold": total_units,
            "unique_products": unique_products,
            "unique_customers": unique_customers,
            "guest_orders": guest_orders,
            "average_order_value": aov,
            "latest_period_revenue_growth_pct": latest_growth,
            "overall_revenue_growth_pct": overall_growth,
        },
        "date_bounds": {
            "min_date": _parse_date(raw.get("min_date")),
            "max_date": _parse_date(raw.get("max_date")),
        },
    }


def get_sales_trends(
    db: Session, filters: AnalyticsFilters, granularity: str
) -> Dict[str, Any]:
    """Return daily, weekly, monthly, or yearly sales series with SQL LAG growth."""
    rows = query_sales_trends(db, filters, granularity=granularity)
    series = [
        {
            "period": str(r["period"]),
            "revenue": _to_float(r["revenue"], 2),
            "orders": int(r["orders"] or 0),
            "units_sold": int(r["units_sold"] or 0),
            "previous_revenue": (
                _to_float(r["previous_revenue"], 2)
                if r["previous_revenue"] is not None
                else None
            ),
            "revenue_growth_pct": (
                _to_float(r["revenue_growth_pct"], 2)
                if r["revenue_growth_pct"] is not None
                else None
            ),
        }
        for r in rows
    ]

    latest_growth = series[-1]["revenue_growth_pct"] if series else None
    return {
        "business_id": filters.business_id,
        "granularity": granularity,
        "has_data": len(series) > 0,
        "total_periods": len(series),
        "latest_growth_pct": latest_growth,
        "series": series,
    }


def get_product_analytics(
    db: Session, filters: AnalyticsFilters, limit: int = 10
) -> Dict[str, Any]:
    """Return top selling, least selling, and product-wise revenue breakdown."""
    raw = query_product_performance(db, filters, limit=limit)

    def _format(items: list) -> list:
        return [
            {
                "rank": int(item["rank"]),
                "stock_code": item["stock_code"],
                "description": item["description"],
                "units_sold": int(item["units_sold"]),
                "orders": int(item["orders"]),
                "revenue": _to_float(item["revenue"], 2),
                "avg_unit_price": _to_float(item["avg_unit_price"], 2),
                "revenue_share_pct": _to_float(item["revenue_share_pct"], 2),
            }
            for item in items
        ]

    top = _format(raw["top_selling_products"])
    least = _format(raw["least_selling_products"])
    rev = _format(raw["product_revenue_breakdown"])

    return {
        "business_id": filters.business_id,
        "has_data": raw["total_unique_products"] > 0,
        "total_unique_products": raw["total_unique_products"],
        "top_selling_products": top,
        "least_selling_products": least,
        "product_revenue_breakdown": rev,
    }


def get_country_analytics(
    db: Session, filters: AnalyticsFilters, limit: int = 20
) -> Dict[str, Any]:
    """Return country-wise revenue, orders, units, and share percentages."""
    raw = query_country_revenue(db, filters, limit=limit)
    countries = [
        {
            "rank": int(item["rank"]),
            "country": item["country"],
            "revenue": _to_float(item["revenue"], 2),
            "orders": int(item["orders"]),
            "units_sold": int(item["units_sold"]),
            "unique_customers": int(item["unique_customers"]),
            "revenue_share_pct": _to_float(item["revenue_share_pct"], 2),
        }
        for item in raw["countries"]
    ]
    return {
        "business_id": filters.business_id,
        "has_data": len(countries) > 0,
        "total_countries": raw["total_countries"],
        "countries": countries,
    }


def get_seasonality_analytics(
    db: Session, filters: AnalyticsFilters
) -> Dict[str, Any]:
    """Return monthly and day-of-week sales seasonality indices."""
    raw = query_seasonality(db, filters)

    by_month = [
        {
            "bucket_index": int(r["bucket_index"]),
            "label": MONTH_NAMES.get(int(r["bucket_index"]), str(r["bucket_index"])),
            "revenue": _to_float(r["revenue"], 2),
            "orders": int(r["orders"]),
            "units_sold": int(r["units_sold"]),
            "seasonality_index": _to_float(r["seasonality_index"], 3),
        }
        for r in raw["by_month"]
    ]

    by_dow = [
        {
            "bucket_index": int(r["bucket_index"]),
            "label": WEEKDAY_NAMES.get(int(r["bucket_index"]), str(r["bucket_index"])),
            "revenue": _to_float(r["revenue"], 2),
            "orders": int(r["orders"]),
            "units_sold": int(r["units_sold"]),
            "seasonality_index": _to_float(r["seasonality_index"], 3),
        }
        for r in raw["by_day_of_week"]
    ]

    peak_month = (
        max(by_month, key=lambda x: x["revenue"])["label"] if by_month else None
    )
    peak_weekday = (
        max(by_dow, key=lambda x: x["revenue"])["label"] if by_dow else None
    )

    return {
        "business_id": filters.business_id,
        "has_data": len(by_month) > 0 or len(by_dow) > 0,
        "peak_month": peak_month,
        "peak_weekday": peak_weekday,
        "by_month": by_month,
        "by_day_of_week": by_dow,
    }


def get_cancellation_analytics(
    db: Session, filters: AnalyticsFilters, limit: int = 10
) -> Dict[str, Any]:
    """Return dedicated cancellation invoice analysis (separated from normal sales)."""
    raw = query_cancellation_analysis(db, filters, limit=limit)
    summary = raw["summary"]

    cancel_invoices = int(summary.get("total_cancellation_invoices") or 0)
    cancel_rows = int(summary.get("total_cancellation_rows") or 0)
    cancel_units = int(summary.get("cancelled_units") or 0)
    cancel_impact = _to_float(summary.get("cancelled_revenue_impact"), 2)
    ordinary_orders = int(summary.get("ordinary_orders_count") or 0)

    total_attempted = ordinary_orders + cancel_invoices
    cancel_rate = (
        round(float(np.divide(cancel_invoices * 100.0, total_attempted)), 2)
        if total_attempted > 0
        else 0.0
    )

    top_products = [
        {
            "stock_code": item["stock_code"],
            "description": item["description"],
            "cancellation_count": int(item["cancellation_count"]),
            "cancelled_units": int(item["cancelled_units"]),
            "cancelled_revenue_impact": _to_float(item["cancelled_revenue_impact"], 2),
        }
        for item in raw["top_cancelled_products"]
    ]

    trend = [
        {
            "period": str(item["period"]),
            "cancellation_invoices": int(item["cancellation_invoices"]),
            "cancelled_units": int(item["cancelled_units"]),
            "cancelled_revenue_impact": _to_float(item["cancelled_revenue_impact"], 2),
        }
        for item in raw["cancellation_trend"]
    ]

    return {
        "business_id": filters.business_id,
        "has_data": cancel_rows > 0 or ordinary_orders > 0,
        "total_cancellation_invoices": cancel_invoices,
        "total_cancellation_rows": cancel_rows,
        "cancelled_units": cancel_units,
        "cancelled_revenue_impact": cancel_impact,
        "ordinary_orders_count": ordinary_orders,
        "cancellation_rate_pct": cancel_rate,
        "top_cancelled_products": top_products,
        "cancellation_trend": trend,
    }


def _detect_anomalies_for_series(
    rows: list[dict], granularity: str
) -> list[dict]:
    """Detect statistically unusual revenue spikes/drops via z-score and period swings."""
    if len(rows) < 3:
        return []

    revenues = np.array([_to_float(r["revenue"], 2) for r in rows], dtype=float)
    mean_rev = float(np.mean(revenues))
    std_rev = float(np.std(revenues))

    anomalies: list[dict] = []
    for idx, row in enumerate(rows):
        rev = float(revenues[idx])
        growth = (
            _to_float(row["revenue_growth_pct"], 2)
            if row.get("revenue_growth_pct") is not None
            else None
        )
        z_score = round((rev - mean_rev) / std_rev, 2) if std_rev > 0 else 0.0

        is_stat_outlier = std_rev > 0 and abs(z_score) >= 1.5
        is_sharp_swing = growth is not None and abs(growth) >= 50.0

        if not (is_stat_outlier or is_sharp_swing):
            continue

        if is_stat_outlier:
            direction = "spike" if z_score > 0 else "drop"
            reason = f"{abs(z_score):.2f}σ {'above' if z_score > 0 else 'below'} {granularity} mean"
            if growth is not None:
                reason += f" ({growth:+.1f}% vs prior)"
        else:
            direction = "spike" if (growth or 0) > 0 else "drop"
            reason = f"{growth:+.1f}% change vs previous {granularity} period"

        anomalies.append(
            {
                "period": str(row["period"]),
                "granularity": granularity,
                "revenue": round(rev, 2),
                "baseline_mean": round(mean_rev, 2),
                "change_pct": growth,
                "z_score": z_score if std_rev > 0 else None,
                "direction": direction,
                "reason": reason,
            }
        )

    anomalies.sort(
        key=lambda item: (
            abs(item["z_score"] or 0.0),
            abs(item["change_pct"] or 0.0),
        ),
        reverse=True,
    )
    return anomalies[:6]


def get_business_insights(db: Session, filters: AnalyticsFilters) -> Dict[str, Any]:
    """Compute best periods, top products, trend direction, and statistical anomalies."""
    daily_rows = query_sales_trends(db, filters, granularity="daily")
    monthly_rows = query_sales_trends(db, filters, granularity="monthly")
    products_data = query_product_performance(db, filters, limit=5)

    has_data = len(daily_rows) > 0

    def _pick_best_period(rows: list[dict]) -> Optional[Dict[str, Any]]:
        if not rows:
            return None
        best = max(rows, key=lambda r: _to_float(r["revenue"], 2))
        return {
            "period": str(best["period"]),
            "revenue": _to_float(best["revenue"], 2),
            "orders": int(best["orders"] or 0),
            "units_sold": int(best["units_sold"] or 0),
        }

    best_month = _pick_best_period(monthly_rows)
    best_day = _pick_best_period(daily_rows)

    rev_products = products_data.get("product_revenue_breakdown", [])
    top_products = products_data.get("top_selling_products", [])

    def _to_best_product(item: Optional[dict]) -> Optional[Dict[str, Any]]:
        if not item:
            return None
        return {
            "stock_code": item["stock_code"],
            "description": item["description"],
            "revenue": _to_float(item["revenue"], 2),
            "units_sold": int(item["units_sold"]),
            "revenue_share_pct": _to_float(item["revenue_share_pct"], 2),
        }

    top_rev_prod = _to_best_product(rev_products[0] if rev_products else None)
    top_vol_prod = _to_best_product(top_products[0] if top_products else None)

    # Trend summary uses monthly series if >= 2 months exist, else daily series
    trend_source = monthly_rows if len(monthly_rows) >= 2 else daily_rows
    trend_unit = "monthly" if len(monthly_rows) >= 2 else "daily"
    if len(trend_source) < 2:
        avg_rev = (
            round(float(np.mean([_to_float(r["revenue"], 2) for r in trend_source])), 2)
            if trend_source
            else 0.0
        )
        sales_trend = {
            "direction": "insufficient_data",
            "periods_analyzed": len(trend_source),
            "average_period_revenue": avg_rev,
            "latest_growth_pct": None,
            "overall_growth_pct": None,
            "summary": (
                "At least 2 sales periods are required to evaluate trend direction."
                if trend_source
                else "No ordinary sales records match the current filters."
            ),
        }
    else:
        revs = np.array([_to_float(r["revenue"], 2) for r in trend_source], dtype=float)
        avg_rev = round(float(np.mean(revs)), 2)
        latest_growth = (
            _to_float(trend_source[-1]["revenue_growth_pct"], 2)
            if trend_source[-1].get("revenue_growth_pct") is not None
            else None
        )
        overall_growth = (
            round(((revs[-1] - revs[0]) / revs[0]) * 100.0, 2) if revs[0] > 0 else None
        )
        if overall_growth is None or abs(overall_growth) < 2.0:
            direction = "stable"
        elif overall_growth > 0:
            direction = "upward"
        else:
            direction = "downward"

        sales_trend = {
            "direction": direction,
            "periods_analyzed": len(trend_source),
            "average_period_revenue": avg_rev,
            "latest_growth_pct": latest_growth,
            "overall_growth_pct": overall_growth,
            "summary": (
                f"{trend_unit.capitalize()} revenue shows an {direction} trajectory "
                f"across {len(trend_source)} periods"
                + (
                    f" ({overall_growth:+.1f}% overall)."
                    if overall_growth is not None
                    else "."
                )
            ),
        }

    unusual_changes = _detect_anomalies_for_series(daily_rows, "daily")
    if not unusual_changes and len(monthly_rows) >= 3:
        unusual_changes = _detect_anomalies_for_series(monthly_rows, "monthly")

    return {
        "business_id": filters.business_id,
        "has_data": has_data,
        "best_month": best_month,
        "best_day": best_day,
        "top_revenue_product": top_rev_prod,
        "top_volume_product": top_vol_prod,
        "sales_trend": sales_trend,
        "unusual_changes": unusual_changes,
    }


def export_sales_report_csv(db: Session, filters: AnalyticsFilters) -> bytes:
    """Export product-level sales performance report as UTF-8 CSV."""
    products_data = get_product_analytics(db, filters, limit=250)
    rows = products_data.get("product_revenue_breakdown", [])
    cols = [
        "rank",
        "stock_code",
        "description",
        "units_sold",
        "orders",
        "revenue",
        "avg_unit_price",
        "revenue_share_pct",
    ]
    buf = io.StringIO()
    if not rows:
        pd.DataFrame(columns=cols).to_csv(buf, index=False)
    else:
        pd.DataFrame(rows)[cols].to_csv(buf, index=False)
    return buf.getvalue().encode("utf-8")
