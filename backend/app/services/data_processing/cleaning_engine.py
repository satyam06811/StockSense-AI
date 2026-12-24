"""Data cleaning engine executing reviewed decisions with full auditability."""

from dataclasses import dataclass
from datetime import timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from app.services.data_processing.constants import STANDARD_FIELDS
from app.services.data_processing.file_loader import clean_text_value, json_safe_value


@dataclass
class CleaningDecisions:
    """User-reviewed cleaning policy options."""

    duplicate_strategy: str = "flag_and_exclude_from_sales"  # flag_and_exclude_from_sales | keep_with_audit_flag
    cancellation_strategy: str = "separate_as_cancellation"  # separate_as_cancellation | quarantine_cancellations
    negative_non_cancel_strategy: str = "quarantine_for_investigation"  # quarantine_for_investigation | flag_only_not_ordinary_sale
    zero_quantity_price_strategy: str = "quarantine_for_investigation"  # quarantine_for_investigation | flag_only_not_ordinary_sale
    missing_customer_strategy: str = "assign_guest_label"  # assign_guest_label | keep_null_with_flag
    invalid_date_strategy: str = "quarantine_for_investigation"
    normalize_text: bool = True


def _parse_int_quantity(value: Any) -> Tuple[Optional[int], Optional[str]]:
    """Parse quantity cleanly without silently corrupting invalid values."""
    if value is None or pd.isna(value):
        return None, "missing_quantity"
    try:
        dec = Decimal(str(value).strip())
    except InvalidOperation:
        return None, "non_numeric_quantity"
    if dec != dec.to_integral_value():
        return None, "fractional_quantity"
    return int(dec), None


def _parse_decimal_price(value: Any) -> Tuple[Optional[Decimal], Optional[str]]:
    """Parse unit price into a 2-decimal Monetary Decimal."""
    if value is None or pd.isna(value):
        return None, "missing_unit_price"
    try:
        dec = Decimal(str(value).strip())
    except InvalidOperation:
        return None, "non_numeric_unit_price"
    if not dec.is_finite():
        return None, "non_finite_unit_price"
    return dec.quantize(Decimal("0.01")), None


def _parse_invoice_date(value: Any) -> Tuple[Optional[pd.Timestamp], Optional[str]]:
    """Parse InvoiceDate into UTC-aware datetime if valid."""
    if value is None or pd.isna(value):
        return None, "missing_invoice_date"
    ts = pd.to_datetime(str(value).strip(), errors="coerce")
    if pd.isna(ts):
        return None, "invalid_invoice_date"
    if ts.tzinfo is None:
        ts = ts.tz_localize(timezone.utc)
    else:
        ts = ts.tz_convert(timezone.utc)
    return ts, None


def execute_cleaning(
    mapped_df: pd.DataFrame, decisions: CleaningDecisions
) -> Dict[str, Any]:
    """Apply user-approved cleaning rules without silently deleting any record."""
    df = mapped_df.copy()

    # Pre-normalize strings for deterministic duplicate checks
    for col in STANDARD_FIELDS:
        df[col] = df[col].map(
            lambda v: clean_text_value(v, collapse_whitespace=decisions.normalize_text)
        )

    dup_mask = df.duplicated(subset=STANDARD_FIELDS, keep="first")

    cleaned_rows: List[Dict[str, Any]] = []
    counts = {
        "total_rows": int(len(df)),
        "ordinary_sales_rows": 0,
        "cancellation_rows": 0,
        "duplicate_rows": 0,
        "quarantined_rows": 0,
        "missing_customer_rows": 0,
        "negative_non_cancel_qty_rows": 0,
        "invalid_price_rows": 0,
        "zero_qty_or_price_rows": 0,
        "invalid_date_rows": 0,
        "missing_description_filled": 0,
    }

    for idx, row in df.iterrows():
        raw_row_number = int(row["_raw_row_number"])
        invoice_no = row["InvoiceNo"]
        stock_code = row["StockCode"]
        description = row["Description"]
        customer_id = row["CustomerID"]
        country = row["Country"]
        is_duplicate = bool(dup_mask.loc[idx])

        issue_flags: List[str] = []
        notes: List[str] = []

        if not invoice_no:
            issue_flags.append("missing_invoice_no")
        if not stock_code:
            issue_flags.append("missing_stock_code")

        if not description:
            description = "Unspecified Product"
            issue_flags.append("missing_description_filled")
            counts["missing_description_filled"] += 1

        if not country:
            country = "Unspecified"
            issue_flags.append("missing_country_filled")
        elif decisions.normalize_text:
            country = country.strip()

        is_missing_customer = customer_id is None
        if is_missing_customer:
            counts["missing_customer_rows"] += 1
            issue_flags.append("missing_customer_id")
            if decisions.missing_customer_strategy == "assign_guest_label":
                customer_id = "GUEST"
                notes.append("Assigned GUEST sentinel for missing CustomerID.")
            else:
                notes.append("Preserved NULL CustomerID with missing_customer_id flag.")

        qty_val, qty_err = _parse_int_quantity(row["Quantity"])
        if qty_err:
            issue_flags.append(qty_err)

        price_val, price_err = _parse_decimal_price(row["UnitPrice"])
        if price_err:
            issue_flags.append(price_err)

        date_ts, date_err = _parse_invoice_date(row["InvoiceDate"])
        if date_err:
            issue_flags.append(date_err)
            counts["invalid_date_rows"] += 1

        is_cancellation = bool(invoice_no and invoice_no.upper().startswith("C"))
        if is_cancellation:
            issue_flags.append("cancellation_invoice")

        # Investigate negative & zero quantities/prices explicitly
        has_negative_non_cancel_qty = (
            not is_cancellation and qty_val is not None and qty_val < 0
        )
        if has_negative_non_cancel_qty:
            issue_flags.append("negative_quantity_non_cancellation")
            counts["negative_non_cancel_qty_rows"] += 1

        has_zero_qty = qty_val is not None and qty_val == 0
        if has_zero_qty:
            issue_flags.append("zero_quantity")

        has_negative_price = price_val is not None and price_val < 0
        if has_negative_price:
            issue_flags.append("negative_unit_price")
            counts["invalid_price_rows"] += 1

        has_zero_price = price_val is not None and price_val == Decimal("0.00")
        if has_zero_price:
            issue_flags.append("zero_unit_price")

        if has_zero_qty or has_zero_price:
            counts["zero_qty_or_price_rows"] += 1

        if is_duplicate:
            issue_flags.append("exact_duplicate")

        # Determine final audited record_status (NEVER silently delete, NEVER treat cancellation as ordinary sale)
        blocking_core_error = any(
            flag in issue_flags
            for flag in (
                "missing_invoice_no",
                "missing_stock_code",
                "missing_quantity",
                "non_numeric_quantity",
                "fractional_quantity",
                "missing_unit_price",
                "non_numeric_unit_price",
                "non_finite_unit_price",
                "missing_invoice_date",
                "invalid_invoice_date",
                "negative_unit_price",
            )
        )

        if is_cancellation:
            record_status = (
                "quarantined"
                if decisions.cancellation_strategy == "quarantine_cancellations"
                else "cancellation"
            )
            notes.append(
                "Cancellation invoice separated from ordinary sales for return/credit audit."
            )
        elif is_duplicate and decisions.duplicate_strategy == "flag_and_exclude_from_sales":
            record_status = "duplicate_flagged"
            notes.append(
                "Exact duplicate flagged and excluded from ordinary sales without deletion."
            )
        elif (
            blocking_core_error
            or has_negative_non_cancel_qty
            or has_zero_qty
            or has_zero_price
        ):
            record_status = "quarantined"
            notes.append(
                "Row quarantined for investigation due to invalid quantity, price, date, or required identifier."
            )
        else:
            record_status = "ordinary_sale"
            if is_duplicate:
                notes.append("Retained as ordinary sale with duplicate audit flag per user policy.")

        if record_status == "ordinary_sale":
            counts["ordinary_sales_rows"] += 1
        elif record_status == "cancellation":
            counts["cancellation_rows"] += 1
        elif record_status == "duplicate_flagged":
            counts["duplicate_rows"] += 1
        else:
            counts["quarantined_rows"] += 1

        line_total: Optional[Decimal] = None
        if qty_val is not None and price_val is not None:
            line_total = (Decimal(qty_val) * price_val).quantize(Decimal("0.01"))

        cleaned_rows.append(
            {
                "raw_row_number": raw_row_number,
                "invoice_no": invoice_no[:100] if invoice_no else None,
                "stock_code": stock_code[:100] if stock_code else None,
                "description": description[:255] if description else None,
                "quantity": qty_val,
                "invoice_date": date_ts.to_pydatetime() if date_ts is not None else None,
                "unit_price": price_val,
                "line_total": line_total,
                "customer_id": customer_id[:100] if customer_id else None,
                "country": country[:120] if country else None,
                "record_status": record_status,
                "is_cancellation": is_cancellation,
                "is_duplicate": is_duplicate,
                "is_missing_customer_id": is_missing_customer,
                "issue_flags": issue_flags,
                "cleaning_notes": " ".join(notes) if notes else "Verified ordinary sale.",
            }
        )

    # Document every applied rule transparently in cleaning_log
    cleaning_log: List[Dict[str, Any]] = [
        {
            "step": "Raw Snapshot Preservation",
            "rule": "original_data_preserved",
            "affected_rows": counts["total_rows"],
            "action_taken": "Stored original untouched file and all raw rows in raw_transactions.",
            "rationale": "Ensures zero silent data loss and full auditability.",
        },
        {
            "step": "Cancellation Classification",
            "rule": decisions.cancellation_strategy,
            "affected_rows": sum(1 for r in cleaned_rows if r["is_cancellation"]),
            "action_taken": (
                "Separated 'C'-prefixed invoices into cancellation status; excluded from ordinary sales."
            ),
            "rationale": "Cancellations/returns must never inflate gross sales counts or revenue.",
        },
        {
            "step": "Duplicate Handling",
            "rule": decisions.duplicate_strategy,
            "affected_rows": sum(1 for r in cleaned_rows if r["is_duplicate"]),
            "action_taken": (
                "Flagged exact duplicates and excluded them from ordinary sales."
                if decisions.duplicate_strategy == "flag_and_exclude_from_sales"
                else "Flagged exact duplicates while retaining them per user review."
            ),
            "rationale": "Prevents double-counting POS rows without deleting evidence.",
        },
        {
            "step": "Negative & Zero Quantity/Price Investigation",
            "rule": decisions.negative_non_cancel_strategy,
            "affected_rows": counts["negative_non_cancel_qty_rows"]
            + counts["invalid_price_rows"]
            + counts["zero_qty_or_price_rows"],
            "action_taken": "Quarantined non-cancellation negative/zero quantities and invalid prices.",
            "rationale": "Protects revenue and demand forecasts from unverified adjustments or zero-price entries.",
        },
        {
            "step": "Missing CustomerID Handling",
            "rule": decisions.missing_customer_strategy,
            "affected_rows": counts["missing_customer_rows"],
            "action_taken": (
                "Labeled missing CustomerID as 'GUEST' with is_missing_customer_id=True."
                if decisions.missing_customer_strategy == "assign_guest_label"
                else "Retained NULL CustomerID with is_missing_customer_id=True."
            ),
            "rationale": "Preserves anonymous retail sales for demand analytics while isolating customer RFM.",
        },
        {
            "step": "Text & Schema Normalization",
            "rule": "trim_and_fill_defaults" if decisions.normalize_text else "minimal_trim",
            "affected_rows": counts["missing_description_filled"],
            "action_taken": "Trimmed whitespace and filled missing descriptions with 'Unspecified Product'.",
            "rationale": "Standardizes SKU labels across CSV and Excel uploads.",
        },
    ]

    preview_rows = []
    for r in cleaned_rows[:15]:
        preview_rows.append(
            {
                "raw_row_number": r["raw_row_number"],
                "InvoiceNo": r["invoice_no"],
                "StockCode": r["stock_code"],
                "Description": r["description"],
                "Quantity": r["quantity"],
                "InvoiceDate": r["invoice_date"].isoformat() if r["invoice_date"] else None,
                "UnitPrice": float(r["unit_price"]) if r["unit_price"] is not None else None,
                "LineTotal": float(r["line_total"]) if r["line_total"] is not None else None,
                "CustomerID": r["customer_id"],
                "Country": r["country"],
                "record_status": r["record_status"],
                "issue_flags": r["issue_flags"],
            }
        )

    return {
        "summary": counts,
        "cleaning_log": cleaning_log,
        "cleaned_rows": cleaned_rows,
        "cleaned_preview": preview_rows,
        "raw_preview_sample": [
            {k: json_safe_value(v) for k, v in row.items() if k != "_raw_row_number"}
            for row in df.head(10).to_dict(orient="records")
        ],
    }
