"""Data quality analysis engine for mapped retail transaction datasets."""

from typing import Any, Dict, List

import numpy as np
import pandas as pd

from app.services.data_processing.constants import STANDARD_FIELDS
from app.services.data_processing.file_loader import clean_text_value, json_safe_value


def _sample_rows(
    df: pd.DataFrame, mask: pd.Series, limit: int = 8
) -> List[Dict[str, Any]]:
    """Extract JSON-safe sample rows matching a boolean mask."""
    subset = df.loc[mask].head(limit)
    results: List[Dict[str, Any]] = []
    for _, row in subset.iterrows():
        item = {"row_number": int(row["_raw_row_number"])}
        for col in STANDARD_FIELDS:
            item[col] = json_safe_value(row[col])
        results.append(item)
    return results


def analyze_mapped_dataframe(mapped_df: pd.DataFrame) -> Dict[str, Any]:
    """Inspect a mapped retail DataFrame and generate a structured Data Quality Report."""
    df = mapped_df.copy()
    total_rows = int(len(df))

    for col in STANDARD_FIELDS:
        df[col] = df[col].map(lambda v: clean_text_value(v, collapse_whitespace=True))

    # Missing value analysis
    missing_summary: List[Dict[str, Any]] = []
    for col in STANDARD_FIELDS:
        missing_count = int(df[col].isna().sum())
        missing_pct = round((missing_count / total_rows) * 100, 2) if total_rows else 0.0
        severity = "info"
        if missing_count > 0:
            if col == "CustomerID":
                severity = "separate_handling"
            elif col in {"InvoiceNo", "StockCode", "Quantity", "InvoiceDate", "UnitPrice"}:
                severity = "high"
            else:
                severity = "medium"
        missing_summary.append(
            {
                "field": col,
                "missing_count": missing_count,
                "missing_pct": missing_pct,
                "severity": severity,
            }
        )

    # Duplicate detection (exact match across all standard fields, keeping first occurrence)
    dup_mask = df.duplicated(subset=STANDARD_FIELDS, keep="first")
    duplicate_count = int(dup_mask.sum())

    # Cancellation invoice detection (InvoiceNo starts with 'C' or 'c')
    invoice_series = df["InvoiceNo"].fillna("").astype(str).str.strip()
    cancel_mask = (~df["InvoiceNo"].isna()) & invoice_series.str.upper().str.startswith("C")
    cancellation_count = int(cancel_mask.sum())

    # Numeric quantity & unit price inspection
    qty_num = pd.to_numeric(df["Quantity"], errors="coerce")
    price_num = pd.to_numeric(df["UnitPrice"], errors="coerce")

    qty_missing_mask = df["Quantity"].isna()
    qty_non_numeric_mask = (~qty_missing_mask) & qty_num.isna()
    qty_negative_all_mask = qty_num < 0
    qty_negative_non_cancel_mask = (~cancel_mask) & (qty_num < 0)
    qty_zero_mask = qty_num == 0

    price_missing_mask = df["UnitPrice"].isna()
    price_non_numeric_mask = (~price_missing_mask) & price_num.isna()
    price_negative_mask = price_num < 0
    price_zero_mask = price_num == 0

    # Date validation
    parsed_dates = pd.to_datetime(df["InvoiceDate"], errors="coerce", format="mixed")
    date_missing_mask = df["InvoiceDate"].isna()
    date_invalid_mask = (~date_missing_mask) & parsed_dates.isna()

    # Missing CustomerID tracked separately
    missing_customer_mask = df["CustomerID"].isna()
    missing_customer_count = int(missing_customer_mask.sum())

    # Estimate rows cleanly qualifying as ordinary sales vs needing action
    core_missing_mask = (
        df["InvoiceNo"].isna()
        | df["StockCode"].isna()
        | df["Quantity"].isna()
        | df["InvoiceDate"].isna()
        | df["UnitPrice"].isna()
    )
    invalid_row_mask = (
        core_missing_mask
        | qty_non_numeric_mask
        | qty_negative_non_cancel_mask
        | qty_zero_mask
        | price_non_numeric_mask
        | price_negative_mask
        | price_zero_mask
        | date_invalid_mask
    )
    usable_ordinary_mask = (~cancel_mask) & (~dup_mask) & (~invalid_row_mask)
    usable_ordinary_count = int(usable_ordinary_mask.sum())

    # Quality score penalizes structural defects, duplicates, and anomalies transparently
    issue_rows = int((cancel_mask | dup_mask | invalid_row_mask).sum())
    if total_rows > 0:
        clean_ratio = max(0.0, (total_rows - issue_rows) / total_rows)
        # Mild penalty for missing CustomerID since guest orders are still valid sales
        customer_penalty = min(8.0, (missing_customer_count / total_rows) * 10.0)
        quality_score = round(max(0.0, min(100.0, clean_ratio * 100.0 - customer_penalty)), 1)
    else:
        quality_score = 0.0

    # Build negative & zero investigation summary
    negative_qty_cancel_count = int((cancel_mask & qty_negative_all_mask).sum())
    invalid_qty_total = int(
        (qty_non_numeric_mask | qty_negative_non_cancel_mask | qty_zero_mask | qty_missing_mask).sum()
    )
    invalid_price_total = int(
        (price_non_numeric_mask | price_negative_mask | price_zero_mask | price_missing_mask).sum()
    )

    return {
        "total_rows": total_rows,
        "usable_ordinary_sales_rows": usable_ordinary_count,
        "quality_score": quality_score,
        "missing_values": missing_summary,
        "missing_customer_id": {
            "count": missing_customer_count,
            "percentage": round((missing_customer_count / total_rows) * 100, 2)
            if total_rows
            else 0.0,
            "handling_note": (
                "Missing CustomerID rows are valid POS/guest transactions and must be "
                "tracked separately rather than silently deleted."
            ),
            "sample_rows": _sample_rows(df, missing_customer_mask, limit=6),
        },
        "duplicate_records": {
            "count": duplicate_count,
            "duplicate_row_numbers_sample": [
                int(x) for x in df.loc[dup_mask, "_raw_row_number"].head(20).tolist()
            ],
            "sample_rows": _sample_rows(df, dup_mask, limit=8),
        },
        "cancellation_invoices": {
            "count": cancellation_count,
            "with_negative_quantity_count": negative_qty_cancel_count,
            "rule": "InvoiceNo begins with 'C' (case-insensitive)",
            "sample_rows": _sample_rows(df, cancel_mask, limit=8),
        },
        "invalid_quantities": {
            "total_flagged": invalid_qty_total,
            "negative_non_cancellation_count": int(qty_negative_non_cancel_mask.sum()),
            "zero_quantity_count": int(qty_zero_mask.sum()),
            "non_numeric_or_missing_count": int((qty_non_numeric_mask | qty_missing_mask).sum()),
            "sample_rows": _sample_rows(
                df,
                qty_negative_non_cancel_mask | qty_zero_mask | qty_non_numeric_mask | qty_missing_mask,
                limit=8,
            ),
        },
        "invalid_prices": {
            "total_flagged": invalid_price_total,
            "negative_price_count": int(price_negative_mask.sum()),
            "zero_price_count": int(price_zero_mask.sum()),
            "non_numeric_or_missing_count": int((price_non_numeric_mask | price_missing_mask).sum()),
            "sample_rows": _sample_rows(
                df,
                price_negative_mask | price_zero_mask | price_non_numeric_mask | price_missing_mask,
                limit=8,
            ),
        },
        "invalid_dates": {
            "count": int((date_invalid_mask | date_missing_mask).sum()),
            "sample_rows": _sample_rows(df, date_invalid_mask | date_missing_mask, limit=6),
        },
        "recommended_decisions": {
            "duplicate_strategy": "flag_and_exclude_from_sales",
            "cancellation_strategy": "separate_as_cancellation",
            "negative_non_cancel_strategy": "quarantine_for_investigation",
            "zero_quantity_price_strategy": "quarantine_for_investigation",
            "missing_customer_strategy": "assign_guest_label",
            "invalid_date_strategy": "quarantine_for_investigation",
            "normalize_text": True,
        },
    }
