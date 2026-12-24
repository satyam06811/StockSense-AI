"""Optimized SQL queries using CTEs, Window Functions, JOINs, Subqueries, and HAVING."""

from typing import Any, Dict, List, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services.analytics.filters import AnalyticsFilters, build_common_where


def _date_expressions(dialect_name: str) -> Dict[str, str]:
    """Return dialect-specific SQL date-truncation and calendar expressions."""
    if dialect_name == "sqlite":
        return {
            "daily": "strftime('%Y-%m-%d', ct.invoice_date)",
            "weekly": (
                "date(ct.invoice_date, '-' || "
                "((CAST(strftime('%w', ct.invoice_date) AS INTEGER) + 6) % 7) || ' days')"
            ),
            "monthly": "strftime('%Y-%m', ct.invoice_date)",
            "yearly": "strftime('%Y', ct.invoice_date)",
            "month_num": "CAST(strftime('%m', ct.invoice_date) AS INTEGER)",
            "dow_num": "(CAST(strftime('%w', ct.invoice_date) AS INTEGER) + 6) % 7",
        }
    # MySQL 8.0+
    return {
        "daily": "DATE_FORMAT(ct.invoice_date, '%Y-%m-%d')",
        "weekly": (
            "DATE_FORMAT(DATE_SUB(DATE(ct.invoice_date), "
            "INTERVAL WEEKDAY(ct.invoice_date) DAY), '%Y-%m-%d')"
        ),
        "monthly": "DATE_FORMAT(ct.invoice_date, '%Y-%m')",
        "yearly": "DATE_FORMAT(ct.invoice_date, '%Y')",
        "month_num": "MONTH(ct.invoice_date)",
        "dow_num": "WEEKDAY(ct.invoice_date)",
    }


def query_filter_options(db: Session, business_id: int) -> Dict[str, Any]:
    """Fetch distinct products, countries, and date bounds for completed uploads."""
    bounds_sql = text(
        """
        SELECT
            MIN(DATE(ct.invoice_date)) AS min_date,
            MAX(DATE(ct.invoice_date)) AS max_date
        FROM cleaned_transactions ct
        INNER JOIN upload_history uh ON uh.id = ct.upload_id
        WHERE ct.business_id = :business_id
          AND uh.upload_status = 'completed'
          AND ct.record_status = 'ordinary_sale'
          AND ct.invoice_date IS NOT NULL
        """
    )
    bounds_row = db.execute(bounds_sql, {"business_id": business_id}).mappings().first()

    # Use normalized products table when populated for instant dropdown loading
    products_sql = text(
        """
        SELECT
            sku AS stock_code,
            product_name AS description
        FROM products
        WHERE business_id = :business_id
        ORDER BY product_name ASC, sku ASC
        LIMIT 250
        """
    )
    product_rows = db.execute(products_sql, {"business_id": business_id}).mappings().all()
    if not product_rows:
        fallback_products_sql = text(
            """
            SELECT
                ct.stock_code AS stock_code,
                MAX(COALESCE(ct.description, ct.stock_code)) AS description
            FROM cleaned_transactions ct
            INNER JOIN upload_history uh ON uh.id = ct.upload_id
            WHERE ct.business_id = :business_id
              AND uh.upload_status = 'completed'
              AND ct.record_status = 'ordinary_sale'
              AND ct.stock_code IS NOT NULL
            GROUP BY ct.stock_code
            HAVING SUM(ct.quantity) > 0
            ORDER BY description ASC, ct.stock_code ASC
            LIMIT 250
            """
        )
        product_rows = (
            db.execute(fallback_products_sql, {"business_id": business_id})
            .mappings()
            .all()
        )

    countries_sql = text(
        """
        SELECT ct.country AS country
        FROM cleaned_transactions ct
        INNER JOIN upload_history uh ON uh.id = ct.upload_id
        WHERE ct.business_id = :business_id
          AND uh.upload_status = 'completed'
          AND ct.record_status = 'ordinary_sale'
          AND ct.country IS NOT NULL
        GROUP BY ct.country
        HAVING COUNT(*) > 0
        ORDER BY ct.country ASC
        """
    )
    country_rows = db.execute(countries_sql, {"business_id": business_id}).scalars().all()

    return {
        "min_date": bounds_row["min_date"] if bounds_row else None,
        "max_date": bounds_row["max_date"] if bounds_row else None,
        "products": [
            {"stock_code": r["stock_code"], "description": r["description"]}
            for r in product_rows
        ],
        "countries": list(country_rows),
    }


def query_kpi_summary(db: Session, filters: AnalyticsFilters) -> Dict[str, Any]:
    """Compute core sales KPIs using JOIN, GROUP BY, and a Subquery for guest orders."""
    where_sql, params = build_common_where(filters, ordinary_only=True)

    sql = text(
        f"""
        WITH filtered_sales AS (
            SELECT
                ct.invoice_no,
                ct.stock_code,
                ct.quantity,
                ct.unit_price,
                (ct.quantity * ct.unit_price) AS computed_line_total,
                ct.customer_id,
                ct.is_missing_customer_id,
                ct.invoice_date
            FROM cleaned_transactions ct
            INNER JOIN upload_history uh ON uh.id = ct.upload_id
            WHERE {where_sql}
        )
        SELECT
            COALESCE(SUM(fs.computed_line_total), 0) AS total_revenue,
            COUNT(DISTINCT fs.invoice_no) AS total_orders,
            COALESCE(SUM(fs.quantity), 0) AS total_units_sold,
            COUNT(DISTINCT fs.stock_code) AS unique_products,
            COUNT(
                DISTINCT CASE
                    WHEN fs.is_missing_customer_id = 0
                     AND fs.customer_id IS NOT NULL
                     AND fs.customer_id != 'GUEST'
                    THEN fs.customer_id
                END
            ) AS unique_customers,
            (
                SELECT COUNT(DISTINCT fs2.invoice_no)
                FROM filtered_sales fs2
                WHERE fs2.is_missing_customer_id = 1 OR fs2.customer_id = 'GUEST'
            ) AS guest_orders,
            MIN(DATE(fs.invoice_date)) AS min_date,
            MAX(DATE(fs.invoice_date)) AS max_date
        FROM filtered_sales fs
        """
    )
    row = db.execute(sql, params).mappings().first()
    return dict(row) if row else {}


def query_sales_trends(
    db: Session, filters: AnalyticsFilters, granularity: str
) -> List[Dict[str, Any]]:
    """Aggregate sales by day/week/month/year and compute period growth via LAG()."""
    dialect = db.bind.dialect.name if db.bind else "mysql"
    date_expr = _date_expressions(dialect)[granularity]
    where_sql, params = build_common_where(filters, ordinary_only=True)

    sql = text(
        f"""
        WITH period_sales AS (
            SELECT
                {date_expr} AS period,
                COALESCE(SUM(ct.quantity * ct.unit_price), 0) AS revenue,
                COUNT(DISTINCT ct.invoice_no) AS orders,
                COALESCE(SUM(ct.quantity), 0) AS units_sold
            FROM cleaned_transactions ct
            INNER JOIN upload_history uh ON uh.id = ct.upload_id
            WHERE {where_sql}
            GROUP BY {date_expr}
            HAVING COUNT(DISTINCT ct.invoice_no) >= 1
        ),
        growth_calc AS (
            SELECT
                period,
                revenue,
                orders,
                units_sold,
                LAG(revenue) OVER (ORDER BY period ASC) AS previous_revenue
            FROM period_sales
        )
        SELECT
            period,
            ROUND(revenue, 2) AS revenue,
            orders,
            units_sold,
            ROUND(previous_revenue, 2) AS previous_revenue,
            CASE
                WHEN previous_revenue IS NULL OR previous_revenue = 0 THEN NULL
                ELSE ROUND(((revenue - previous_revenue) * 100.0) / previous_revenue, 2)
            END AS revenue_growth_pct
        FROM growth_calc
        ORDER BY period ASC
        """
    )
    rows = db.execute(sql, params).mappings().all()
    return [dict(r) for r in rows]


def query_product_performance(
    db: Session, filters: AnalyticsFilters, limit: int = 10
) -> Dict[str, Any]:
    """Compute product revenue, rankings, and revenue share via a single CTE + Window pass."""
    where_sql, params = build_common_where(filters, ordinary_only=True)

    sql = text(
        f"""
        WITH product_agg AS (
            SELECT
                ct.stock_code AS stock_code,
                MAX(COALESCE(ct.description, ct.stock_code)) AS description,
                COALESCE(SUM(ct.quantity), 0) AS units_sold,
                COUNT(DISTINCT ct.invoice_no) AS orders,
                COALESCE(SUM(ct.quantity * ct.unit_price), 0) AS revenue
            FROM cleaned_transactions ct
            INNER JOIN upload_history uh ON uh.id = ct.upload_id
            WHERE {where_sql}
            GROUP BY ct.stock_code
            HAVING SUM(ct.quantity) > 0 AND SUM(ct.quantity * ct.unit_price) > 0
        ),
        ranked_products AS (
            SELECT
                stock_code,
                description,
                units_sold,
                orders,
                ROUND(revenue, 2) AS revenue,
                ROUND(revenue * 1.0 / NULLIF(units_sold, 0), 2) AS avg_unit_price,
                ROUND((revenue * 100.0) / NULLIF(SUM(revenue) OVER (), 0), 2) AS revenue_share_pct,
                RANK() OVER (ORDER BY units_sold DESC, revenue DESC) AS top_rank,
                RANK() OVER (ORDER BY units_sold ASC, revenue ASC) AS least_rank,
                ROW_NUMBER() OVER (ORDER BY revenue DESC, units_sold DESC) AS revenue_rank
            FROM product_agg
        )
        SELECT * FROM ranked_products
        """
    )

    all_rows = [dict(r) for r in db.execute(sql, params).mappings().all()]
    total_unique = len(all_rows)

    def _pick(rank_key: str, sort_keys: tuple) -> List[Dict[str, Any]]:
        sorted_rows = sorted(all_rows, key=sort_keys)
        return [
            {
                "rank": r[rank_key],
                "stock_code": r["stock_code"],
                "description": r["description"],
                "units_sold": r["units_sold"],
                "orders": r["orders"],
                "revenue": r["revenue"],
                "avg_unit_price": r["avg_unit_price"],
                "revenue_share_pct": r["revenue_share_pct"],
            }
            for r in sorted_rows[:limit]
        ]

    top_rows = _pick("top_rank", lambda r: (-r["units_sold"], -r["revenue"]))
    least_rows = _pick("least_rank", lambda r: (r["units_sold"], r["revenue"]))
    rev_rows = _pick("revenue_rank", lambda r: (-r["revenue"], -r["units_sold"]))

    return {
        "total_unique_products": total_unique,
        "top_selling_products": top_rows,
        "least_selling_products": least_rows,
        "product_revenue_breakdown": rev_rows,
    }


def query_country_revenue(
    db: Session, filters: AnalyticsFilters, limit: int = 20
) -> Dict[str, Any]:
    """Compute country-wise revenue breakdown with share % via Window Function."""
    where_sql, params = build_common_where(filters, ordinary_only=True)
    params["limit"] = limit

    sql = text(
        f"""
        WITH country_agg AS (
            SELECT
                COALESCE(ct.country, 'Unspecified') AS country,
                COALESCE(SUM(ct.quantity * ct.unit_price), 0) AS revenue,
                COUNT(DISTINCT ct.invoice_no) AS orders,
                COALESCE(SUM(ct.quantity), 0) AS units_sold,
                COUNT(
                    DISTINCT CASE
                        WHEN ct.is_missing_customer_id = 0
                         AND ct.customer_id IS NOT NULL
                         AND ct.customer_id != 'GUEST'
                        THEN ct.customer_id
                    END
                ) AS unique_customers
            FROM cleaned_transactions ct
            INNER JOIN upload_history uh ON uh.id = ct.upload_id
            WHERE {where_sql}
            GROUP BY COALESCE(ct.country, 'Unspecified')
            HAVING COUNT(DISTINCT ct.invoice_no) >= 1
        ),
        ranked_countries AS (
            SELECT
                RANK() OVER (ORDER BY revenue DESC) AS `rank`,
                country,
                ROUND(revenue, 2) AS revenue,
                orders,
                units_sold,
                unique_customers,
                ROUND((revenue * 100.0) / NULLIF(SUM(revenue) OVER (), 0), 2) AS revenue_share_pct
            FROM country_agg
        )
        SELECT *
        FROM ranked_countries
        ORDER BY revenue DESC, country ASC
        LIMIT :limit
        """
    )
    rows = [dict(r) for r in db.execute(sql, params).mappings().all()]

    count_sql = text(
        f"""
        SELECT COUNT(DISTINCT COALESCE(ct.country, 'Unspecified'))
        FROM cleaned_transactions ct
        INNER JOIN upload_history uh ON uh.id = ct.upload_id
        WHERE {where_sql}
        """
    )
    total_countries = int(db.execute(count_sql, params).scalar() or 0)
    return {"total_countries": total_countries, "countries": rows}


def query_seasonality(
    db: Session, filters: AnalyticsFilters
) -> Dict[str, List[Dict[str, Any]]]:
    """Aggregate sales by calendar month and weekday with SQL Window averages."""
    dialect = db.bind.dialect.name if db.bind else "mysql"
    exprs = _date_expressions(dialect)
    where_sql, params = build_common_where(filters, ordinary_only=True)

    month_sql = text(
        f"""
        WITH monthly_buckets AS (
            SELECT
                {exprs['month_num']} AS bucket_index,
                COALESCE(SUM(ct.quantity * ct.unit_price), 0) AS revenue,
                COUNT(DISTINCT ct.invoice_no) AS orders,
                COALESCE(SUM(ct.quantity), 0) AS units_sold
            FROM cleaned_transactions ct
            INNER JOIN upload_history uh ON uh.id = ct.upload_id
            WHERE {where_sql}
            GROUP BY {exprs['month_num']}
            HAVING COUNT(DISTINCT ct.invoice_no) >= 1
        )
        SELECT
            bucket_index,
            ROUND(revenue, 2) AS revenue,
            orders,
            units_sold,
            ROUND(revenue * 1.0 / NULLIF(AVG(revenue) OVER (), 0), 3) AS seasonality_index
        FROM monthly_buckets
        ORDER BY bucket_index ASC
        """
    )

    dow_sql = text(
        f"""
        WITH dow_buckets AS (
            SELECT
                {exprs['dow_num']} AS bucket_index,
                COALESCE(SUM(ct.quantity * ct.unit_price), 0) AS revenue,
                COUNT(DISTINCT ct.invoice_no) AS orders,
                COALESCE(SUM(ct.quantity), 0) AS units_sold
            FROM cleaned_transactions ct
            INNER JOIN upload_history uh ON uh.id = ct.upload_id
            WHERE {where_sql}
            GROUP BY {exprs['dow_num']}
            HAVING COUNT(DISTINCT ct.invoice_no) >= 1
        )
        SELECT
            bucket_index,
            ROUND(revenue, 2) AS revenue,
            orders,
            units_sold,
            ROUND(revenue * 1.0 / NULLIF(AVG(revenue) OVER (), 0), 3) AS seasonality_index
        FROM dow_buckets
        ORDER BY bucket_index ASC
        """
    )

    return {
        "by_month": [dict(r) for r in db.execute(month_sql, params).mappings().all()],
        "by_day_of_week": [
            dict(r) for r in db.execute(dow_sql, params).mappings().all()
        ],
    }


def query_cancellation_analysis(
    db: Session, filters: AnalyticsFilters, limit: int = 10
) -> Dict[str, Any]:
    """Analyze cancellation invoices separately from ordinary sales using CTEs & Subqueries."""
    dialect = db.bind.dialect.name if db.bind else "mysql"
    month_expr = _date_expressions(dialect)["monthly"]
    cancel_where, cancel_params = build_common_where(filters, ordinary_only=False)
    ord_where, ord_params = build_common_where(
        filters, ordinary_only=True, table_alias="ct2", upload_alias="uh2"
    )

    # Combine bind parameters safely (same keys, identical values)
    merged_params = {**ord_params, **cancel_params, "limit": limit}

    summary_sql = text(
        f"""
        WITH cancellation_rows AS (
            SELECT
                ct.invoice_no,
                ct.quantity,
                ct.unit_price
            FROM cleaned_transactions ct
            INNER JOIN upload_history uh ON uh.id = ct.upload_id
            WHERE {cancel_where}
        )
        SELECT
            COUNT(DISTINCT cr.invoice_no) AS total_cancellation_invoices,
            COUNT(*) AS total_cancellation_rows,
            COALESCE(SUM(ABS(COALESCE(cr.quantity, 0))), 0) AS cancelled_units,
            ROUND(
                COALESCE(SUM(ABS(COALESCE(cr.quantity, 0) * COALESCE(cr.unit_price, 0))), 0),
                2
            ) AS cancelled_revenue_impact,
            (
                SELECT COUNT(DISTINCT ct2.invoice_no)
                FROM cleaned_transactions ct2
                INNER JOIN upload_history uh2 ON uh2.id = ct2.upload_id
                WHERE {ord_where}
            ) AS ordinary_orders_count
        FROM cancellation_rows cr
        """
    )
    summary_row = dict(db.execute(summary_sql, merged_params).mappings().first() or {})

    top_products_sql = text(
        f"""
        SELECT
            COALESCE(ct.stock_code, 'UNKNOWN') AS stock_code,
            MAX(COALESCE(p.product_name, ct.description, ct.stock_code, 'Unknown')) AS description,
            COUNT(DISTINCT ct.invoice_no) AS cancellation_count,
            COALESCE(SUM(ABS(COALESCE(ct.quantity, 0))), 0) AS cancelled_units,
            ROUND(
                COALESCE(SUM(ABS(COALESCE(ct.quantity, 0) * COALESCE(ct.unit_price, 0))), 0),
                2
            ) AS cancelled_revenue_impact
        FROM cleaned_transactions ct
        INNER JOIN upload_history uh ON uh.id = ct.upload_id
        LEFT JOIN products p
            ON p.business_id = ct.business_id AND p.sku = ct.stock_code
        WHERE {cancel_where}
        GROUP BY COALESCE(ct.stock_code, 'UNKNOWN')
        HAVING COUNT(*) >= 1
        ORDER BY cancelled_revenue_impact DESC, cancellation_count DESC
        LIMIT :limit
        """
    )
    top_cancelled = [
        dict(r) for r in db.execute(top_products_sql, merged_params).mappings().all()
    ]

    trend_sql = text(
        f"""
        SELECT
            {month_expr} AS period,
            COUNT(DISTINCT ct.invoice_no) AS cancellation_invoices,
            COALESCE(SUM(ABS(COALESCE(ct.quantity, 0))), 0) AS cancelled_units,
            ROUND(
                COALESCE(SUM(ABS(COALESCE(ct.quantity, 0) * COALESCE(ct.unit_price, 0))), 0),
                2
            ) AS cancelled_revenue_impact
        FROM cleaned_transactions ct
        INNER JOIN upload_history uh ON uh.id = ct.upload_id
        WHERE {cancel_where}
        GROUP BY {month_expr}
        HAVING COUNT(*) >= 1
        ORDER BY period ASC
        """
    )
    trend_rows = [
        dict(r) for r in db.execute(trend_sql, merged_params).mappings().all()
    ]

    return {
        "summary": summary_row,
        "top_cancelled_products": top_cancelled,
        "cancellation_trend": trend_rows,
    }
