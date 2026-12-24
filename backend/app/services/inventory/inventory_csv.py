"""CSV and Excel parser for user-uploaded inventory snapshots."""

import re
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional

import pandas as pd

from app.core.config import settings
from app.services.data_processing.file_loader import (
    FileValidationError,
    clean_text_value,
    load_dataframe_from_bytes,
    load_dataframe_from_path,
    validate_upload_file,
)

INVENTORY_FIELD_ALIASES: Dict[str, List[str]] = {
    "sku": ["sku", "stockcode", "skuid", "productcode", "itemcode"],
    "product_name": ["productname", "description", "itemname", "name"],
    "category": ["category", "productcategory", "department"],
    "selling_price": ["sellingprice", "price", "unitprice", "retailprice"],
    "opening_stock": ["openingstock", "initialstock", "beginningstock", "startstock"],
    "current_stock": ["currentstock", "stockonhand", "onhand", "qtyonhand", "stock", "quantity"],
    "minimum_stock": ["minimumstock", "minstock", "minthreshold", "parlevel"],
    "lead_time_days": ["leadtimedays", "leadtime", "supplierleadtime"],
    "safety_stock": ["safetystock", "safetystockoverride", "bufferstock"],
    "reorder_quantity": ["reorderquantity", "reorderqty", "orderqty"],
    "unit_cost": ["unitcost", "cost", "costprice", "purchasecost"],
    "supplier_name": ["suppliername", "supplier", "vendor", "vendorname"],
    "supplier_contact": ["suppliercontact", "supplieremail", "vendorcontact", "contact"],
    "stock_as_of_date": ["stockasofdate", "asofdate", "snapshotdate", "date"],
}


def _norm_col(col: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(col).lower())


def _parse_optional_int(val: Any) -> Optional[int]:
    cleaned = clean_text_value(val)
    if cleaned is None:
        return None
    try:
        dec = Decimal(cleaned)
        return int(dec)
    except (InvalidOperation, ValueError):
        return None


def _parse_optional_decimal(val: Any) -> Optional[Decimal]:
    cleaned = clean_text_value(val)
    if cleaned is None:
        return None
    try:
        dec = Decimal(cleaned)
        return dec.quantize(Decimal("0.01")) if dec >= 0 else None
    except InvalidOperation:
        return None


def _parse_optional_date(val: Any) -> Optional[date]:
    cleaned = clean_text_value(val)
    if cleaned is None:
        return None
    ts = pd.to_datetime(cleaned, errors="coerce")
    return ts.date() if not pd.isna(ts) else None


def parse_inventory_upload(filename: str, content: bytes) -> Dict[str, Any]:
    """Validate and parse an inventory CSV/XLSX/XLS file into normalized row dicts."""
    _safe_name, ext = validate_upload_file(
        filename=filename,
        content=content,
        max_size_mb=settings.MAX_UPLOAD_SIZE_MB,
    )
    df = load_dataframe_from_bytes(content=content, file_ext=ext)
    return _parse_inventory_dataframe(df)


def parse_inventory_upload_from_path(file_path: str, file_ext: str) -> Dict[str, Any]:
    """Parse an already-validated inventory temp file on disk."""
    df = load_dataframe_from_path(file_path=file_path, file_ext=file_ext)
    return _parse_inventory_dataframe(df)


def _parse_inventory_dataframe(df: pd.DataFrame) -> Dict[str, Any]:
    """Normalize and validate an inventory DataFrame."""

    col_lookup: Dict[str, str] = {}
    norm_to_orig = {_norm_col(c): c for c in df.columns}

    for target_field, aliases in INVENTORY_FIELD_ALIASES.items():
        for alias in aliases:
            if alias in norm_to_orig:
                col_lookup[target_field] = norm_to_orig[alias]
                break

    if "sku" not in col_lookup or "current_stock" not in col_lookup:
        raise FileValidationError(
            "Inventory file must contain 'sku' (or StockCode) and 'current_stock' (or StockOnHand) columns."
        )

    parsed_rows: List[Dict[str, Any]] = []
    warnings: List[str] = []
    skipped_count = 0

    for idx, row in df.iterrows():
        row_num = int(idx) + 1
        sku = clean_text_value(row.get(col_lookup["sku"]))
        current_stock = _parse_optional_int(row.get(col_lookup["current_stock"]))

        if not sku or current_stock is None or current_stock < 0:
            skipped_count += 1
            warnings.append(
                f"Row {row_num}: Skipped due to missing SKU or invalid negative/non-numeric current_stock."
            )
            continue

        opening_stock = (
            _parse_optional_int(row.get(col_lookup["opening_stock"]))
            if "opening_stock" in col_lookup
            else None
        )
        minimum_stock = (
            _parse_optional_int(row.get(col_lookup["minimum_stock"]))
            if "minimum_stock" in col_lookup
            else None
        )
        lead_time = (
            _parse_optional_int(row.get(col_lookup["lead_time_days"]))
            if "lead_time_days" in col_lookup
            else None
        )
        safety_stock = (
            _parse_optional_int(row.get(col_lookup["safety_stock"]))
            if "safety_stock" in col_lookup
            else None
        )
        reorder_qty = (
            _parse_optional_int(row.get(col_lookup["reorder_quantity"]))
            if "reorder_quantity" in col_lookup
            else None
        )

        parsed_rows.append(
            {
                "sku": sku[:100],
                "product_name": (
                    clean_text_value(row.get(col_lookup["product_name"]))
                    if "product_name" in col_lookup
                    else None
                ),
                "category": (
                    clean_text_value(row.get(col_lookup["category"]))
                    if "category" in col_lookup
                    else "Retail"
                ),
                "selling_price": (
                    _parse_optional_decimal(row.get(col_lookup["selling_price"]))
                    if "selling_price" in col_lookup
                    else None
                ),
                "opening_stock": (
                    opening_stock
                    if opening_stock is not None and opening_stock >= 0
                    else current_stock
                ),
                "current_stock": current_stock,
                "minimum_stock": (
                    minimum_stock
                    if minimum_stock is not None and minimum_stock >= 0
                    else 0
                ),
                "lead_time_days": (
                    lead_time if lead_time is not None and lead_time >= 1 else None
                ),
                "safety_stock_override": (
                    safety_stock
                    if safety_stock is not None and safety_stock >= 0
                    else None
                ),
                "reorder_quantity": (
                    reorder_qty if reorder_qty is not None and reorder_qty >= 1 else None
                ),
                "unit_cost": (
                    _parse_optional_decimal(row.get(col_lookup["unit_cost"]))
                    if "unit_cost" in col_lookup
                    else None
                ),
                "supplier_name": (
                    clean_text_value(row.get(col_lookup["supplier_name"]))
                    if "supplier_name" in col_lookup
                    else None
                ),
                "supplier_contact": (
                    clean_text_value(row.get(col_lookup["supplier_contact"]))
                    if "supplier_contact" in col_lookup
                    else None
                ),
                "stock_as_of_date": (
                    _parse_optional_date(row.get(col_lookup["stock_as_of_date"]))
                    if "stock_as_of_date" in col_lookup
                    else None
                ),
            }
        )

    return {
        "rows_processed": int(len(df)),
        "parsed_rows": parsed_rows,
        "skipped_count": skipped_count,
        "warnings": warnings[:25],
    }
