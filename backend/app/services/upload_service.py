"""Service orchestrating dataset upload, raw preservation, quality checks, and cleaning."""

from collections import defaultdict
from dataclasses import asdict
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import delete, func, insert, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.business import Business
from app.models.customer import Customer
from app.models.product import Product
from app.models.sale import Sale, SaleItem
from app.models.upload_data import CleanedTransaction, RawTransaction
from app.models.upload_history import UploadHistory
from app.services.data_processing import (
    REQUIRED_STANDARD_FIELDS,
    STANDARD_FIELDS,
    CleaningDecisions,
    ColumnMappingError,
    FileValidationError,
    analyze_mapped_dataframe,
    apply_column_mapping,
    dataframe_preview_rows,
    ensure_safe_download_path,
    execute_cleaning,
    json_safe_value,
    load_dataframe_from_bytes,
    load_dataframe_from_path,
    move_temp_to_original_storage,
    save_original_file,
    suggest_column_mapping,
    validate_column_mapping,
    validate_upload_file,
)


class UploadNotFoundError(LookupError):
    """Raised when an upload record does not exist for the owned business."""


class UploadStateError(ValueError):
    """Raised when an upload operation is called out of workflow order."""


def get_owned_upload(
    db: Session, business: Business, upload_id: int
) -> UploadHistory:
    """Fetch an upload record strictly verifying business ownership."""
    upload = db.scalar(
        select(UploadHistory).where(
            UploadHistory.id == upload_id,
            UploadHistory.business_id == business.id,
        )
    )
    if upload is None:
        raise UploadNotFoundError("Upload record not found or access denied.")
    return upload


def create_upload_and_inspect_from_temp(
    db: Session,
    business: Business,
    temp_path: Path,
    safe_name: str,
    ext: str,
    file_size_bytes: int,
) -> Dict[str, Any]:
    """Parse a streamed temp file, move it to permanent storage, and persist raw rows."""
    try:
        df = load_dataframe_from_path(str(temp_path), ext)
        detected_columns = list(df.columns)
        suggested_mapping = suggest_column_mapping(detected_columns)
        raw_preview = dataframe_preview_rows(df, limit=15)

        saved_path = move_temp_to_original_storage(
            business_id=business.id,
            safe_filename=safe_name,
            temp_path=temp_path,
            storage_root=settings.UPLOAD_STORAGE_DIR,
        )

        upload = UploadHistory(
            business_id=business.id,
            file_name=safe_name,
            file_type=ext.lstrip("."),
            file_size_bytes=file_size_bytes,
            original_file_path=saved_path,
            upload_status="uploaded",
            total_rows=int(len(df)),
            detected_columns_json=detected_columns,
            column_mapping_json=suggested_mapping,
        )

        try:
            db.add(upload)
            db.flush()

            raw_objects: List[RawTransaction] = []
            for idx, series in df.iterrows():
                payload = {col: json_safe_value(series[col]) for col in detected_columns}
                raw_objects.append(
                    RawTransaction(
                        upload_id=upload.id,
                        business_id=business.id,
                        row_number=int(idx) + 1,
                        raw_payload=payload,
                    )
                )
            db.add_all(raw_objects)
            db.commit()
            db.refresh(upload)
        except SQLAlchemyError as exc:
            db.rollback()
            raise RuntimeError(
                f"Failed to store raw upload data: {exc.__class__.__name__}"
            ) from exc

        return {
            "upload_id": upload.id,
            "business_id": business.id,
            "file_name": upload.file_name,
            "file_type": upload.file_type,
            "file_size_bytes": upload.file_size_bytes,
            "upload_status": upload.upload_status,
            "total_rows": upload.total_rows,
            "detected_columns": detected_columns,
            "standard_fields": STANDARD_FIELDS,
            "required_fields": REQUIRED_STANDARD_FIELDS,
            "suggested_mapping": suggested_mapping,
            "raw_preview": raw_preview,
            "created_at": upload.created_at,
        }
    finally:
        temp_path.unlink(missing_ok=True)


def create_upload_and_inspect(
    db: Session,
    business: Business,
    filename: str,
    content: bytes,
) -> Dict[str, Any]:
    """Validate uploaded CSV/Excel file, persist original data, and return preview."""
    safe_name, ext = validate_upload_file(
        filename=filename,
        content=content,
        max_size_mb=settings.MAX_UPLOAD_SIZE_MB,
    )

    df = load_dataframe_from_bytes(content=content, file_ext=ext)
    detected_columns = list(df.columns)
    suggested_mapping = suggest_column_mapping(detected_columns)
    raw_preview = dataframe_preview_rows(df, limit=15)

    saved_path = save_original_file(
        business_id=business.id,
        safe_filename=safe_name,
        content=content,
        storage_root=settings.UPLOAD_STORAGE_DIR,
    )

    upload = UploadHistory(
        business_id=business.id,
        file_name=safe_name,
        file_type=ext.lstrip("."),
        file_size_bytes=len(content),
        original_file_path=saved_path,
        upload_status="uploaded",
        total_rows=int(len(df)),
        detected_columns_json=detected_columns,
        column_mapping_json=suggested_mapping,
    )

    try:
        db.add(upload)
        db.flush()

        # Persist immutable raw rows separately from processed data
        raw_objects: List[RawTransaction] = []
        for idx, series in df.iterrows():
            payload = {col: json_safe_value(series[col]) for col in detected_columns}
            raw_objects.append(
                RawTransaction(
                    upload_id=upload.id,
                    business_id=business.id,
                    row_number=int(idx) + 1,
                    raw_payload=payload,
                )
            )
        db.add_all(raw_objects)
        db.commit()
        db.refresh(upload)
    except SQLAlchemyError as exc:
        db.rollback()
        raise RuntimeError(f"Failed to store raw upload data: {exc.__class__.__name__}") from exc

    return {
        "upload_id": upload.id,
        "business_id": business.id,
        "file_name": upload.file_name,
        "file_type": upload.file_type,
        "file_size_bytes": upload.file_size_bytes,
        "upload_status": upload.upload_status,
        "total_rows": upload.total_rows,
        "detected_columns": detected_columns,
        "standard_fields": STANDARD_FIELDS,
        "required_fields": REQUIRED_STANDARD_FIELDS,
        "suggested_mapping": suggested_mapping,
        "raw_preview": raw_preview,
        "created_at": upload.created_at,
    }


def _load_dataframe_for_upload(db: Session, upload: UploadHistory) -> Any:
    """Reload original DataFrame from file on disk or fallback to raw_transactions."""
    if upload.original_file_path and upload.file_type:
        try:
            return load_dataframe_from_path(
                upload.original_file_path, f".{upload.file_type}"
            )
        except FileValidationError:
            pass

    raw_rows = db.scalars(
        select(RawTransaction)
        .where(RawTransaction.upload_id == upload.id)
        .order_by(RawTransaction.row_number.asc())
    ).all()
    if not raw_rows:
        raise FileValidationError("No raw records available for this upload.")

    import pandas as pd

    return pd.DataFrame([row.raw_payload for row in raw_rows])


def analyze_upload_quality(
    db: Session,
    business: Business,
    upload_id: int,
    mapping: Dict[str, Optional[str]],
) -> Dict[str, Any]:
    """Validate column mapping and generate the Data Quality Report."""
    upload = get_owned_upload(db, business, upload_id)
    df = _load_dataframe_for_upload(db, upload)
    detected_columns = upload.detected_columns_json or list(df.columns)

    validated_mapping = validate_column_mapping(mapping, detected_columns)
    mapped_df = apply_column_mapping(df, validated_mapping)
    report = analyze_mapped_dataframe(mapped_df)

    upload.column_mapping_json = validated_mapping
    upload.quality_report_json = report
    upload.duplicate_rows = report["duplicate_records"]["count"]
    upload.cancellation_rows = report["cancellation_invoices"]["count"]
    upload.missing_customer_rows = report["missing_customer_id"]["count"]
    upload.upload_status = "analyzed"
    upload.error_message = None

    try:
        db.commit()
        db.refresh(upload)
    except SQLAlchemyError as exc:
        db.rollback()
        raise RuntimeError(f"Failed to save quality report: {exc.__class__.__name__}") from exc

    return {
        "upload_id": upload.id,
        "business_id": business.id,
        "file_name": upload.file_name,
        "upload_status": upload.upload_status,
        "column_mapping": validated_mapping,
        "quality_report": report,
    }


def _sync_ordinary_sales_to_core_tables(
    db: Session,
    business_id: int,
    ordinary_rows: List[Dict[str, Any]],
) -> None:
    """Sync verified ordinary_sale records into products, customers, sales, and sale_items.

    Cancellation rows, quarantined rows, and excluded duplicates are NEVER written here.
    """
    if not ordinary_rows:
        return

    # 1. Upsert Products by (business_id, sku)
    existing_products = {
        p.sku: p
        for p in db.scalars(
            select(Product).where(Product.business_id == business_id)
        ).all()
    }

    for row in ordinary_rows:
        sku = row["stock_code"]
        if not sku:
            continue
        if sku not in existing_products:
            product = Product(
                business_id=business_id,
                product_name=(row["description"] or sku)[:200],
                sku=sku[:100],
                category="Retail",
                selling_price=row["unit_price"] or Decimal("0.00"),
            )
            db.add(product)
            existing_products[sku] = product

    db.flush()

    # 2. Register non-guest Customers cleanly without fabricating fake emails
    known_customer_names = {
        c.customer_name
        for c in db.scalars(
            select(Customer).where(Customer.business_id == business_id)
        ).all()
    }
    for row in ordinary_rows:
        if row["is_missing_customer_id"] or not row["customer_id"]:
            continue
        cust_label = f"Customer {row['customer_id']}"[:150]
        if cust_label not in known_customer_names:
            db.add(
                Customer(
                    business_id=business_id,
                    customer_name=cust_label,
                    email=None,
                )
            )
            known_customer_names.add(cust_label)

    # 3. Group ordinary sales by invoice_number into Sale + SaleItem records
    existing_invoices = set(
        db.scalars(
            select(Sale.invoice_number).where(Sale.business_id == business_id)
        ).all()
    )
    grouped_invoices: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for row in ordinary_rows:
        inv_no = row["invoice_no"]
        if inv_no and inv_no not in existing_invoices:
            grouped_invoices[inv_no].append(row)

    for inv_no, lines in grouped_invoices.items():
        first_date = lines[0]["invoice_date"]
        if first_date is None:
            continue
        total_amount = sum(
            (line["line_total"] or Decimal("0.00")) for line in lines
        )
        sale = Sale(
            business_id=business_id,
            invoice_number=inv_no[:100],
            invoice_date=first_date.date(),
            total_amount=Decimal(total_amount).quantize(Decimal("0.01")),
        )
        db.add(sale)
        db.flush()

        for line in lines:
            product = existing_products.get(line["stock_code"])
            if product is None or line["quantity"] is None or line["unit_price"] is None:
                continue
            db.add(
                SaleItem(
                    sale_id=sale.id,
                    product_id=product.id,
                    quantity=line["quantity"],
                    unit_price=line["unit_price"],
                )
            )


def apply_cleaning_and_persist(
    db: Session,
    business: Business,
    upload_id: int,
    decisions: CleaningDecisions,
) -> Dict[str, Any]:
    """Execute reviewed cleaning decisions and persist cleaned_transactions separately."""
    upload = get_owned_upload(db, business, upload_id)
    if not upload.column_mapping_json:
        raise UploadStateError(
            "Column mapping must be confirmed and analyzed before cleaning."
        )

    df = _load_dataframe_for_upload(db, upload)
    detected_columns = upload.detected_columns_json or list(df.columns)
    validated_mapping = validate_column_mapping(
        upload.column_mapping_json, detected_columns
    )
    mapped_df = apply_column_mapping(df, validated_mapping)

    result = execute_cleaning(mapped_df, decisions)
    summary = result["summary"]
    cleaned_rows = result["cleaned_rows"]

    try:
        # Replace previous cleaned snapshot for this upload if re-run, keeping raw untouched
        db.execute(
            delete(CleanedTransaction).where(
                CleanedTransaction.upload_id == upload.id,
                CleanedTransaction.business_id == business.id,
            )
        )

        batch_size = 5000
        for start in range(0, len(cleaned_rows), batch_size):
            batch = [
                {
                    "upload_id": upload.id,
                    "business_id": business.id,
                    **row,
                }
                for row in cleaned_rows[start : start + batch_size]
            ]
            db.execute(insert(CleanedTransaction), batch)

        ordinary_only = [
            row for row in cleaned_rows if row["record_status"] == "ordinary_sale"
        ]
        _sync_ordinary_sales_to_core_tables(db, business.id, ordinary_only)

        upload.upload_status = "completed"
        upload.total_rows = summary["total_rows"]
        upload.ordinary_sales_rows = summary["ordinary_sales_rows"]
        upload.cancellation_rows = summary["cancellation_rows"]
        upload.quarantined_rows = summary["quarantined_rows"]
        upload.duplicate_rows = summary["duplicate_rows"]
        upload.missing_customer_rows = summary["missing_customer_rows"]
        upload.cleaning_decisions_json = asdict(decisions)
        upload.cleaning_log_json = result["cleaning_log"]
        upload.error_message = None

        db.commit()
        db.refresh(upload)
    except SQLAlchemyError as exc:
        db.rollback()
        upload.upload_status = "failed"
        upload.error_message = f"Persistence error: {exc.__class__.__name__}"
        db.commit()
        raise RuntimeError(f"Failed to persist cleaned dataset: {exc.__class__.__name__}") from exc

    return {
        "upload_id": upload.id,
        "business_id": business.id,
        "file_name": upload.file_name,
        "upload_status": upload.upload_status,
        "summary": summary,
        "cleaning_log": result["cleaning_log"],
        "cleaned_preview": result["cleaned_preview"],
    }


def list_upload_history(db: Session, business: Business) -> List[UploadHistory]:
    """Return upload history strictly for the owned business ordered newest first."""
    return list(
        db.scalars(
            select(UploadHistory)
            .where(UploadHistory.business_id == business.id)
            .order_by(UploadHistory.created_at.desc(), UploadHistory.id.desc())
        ).all()
    )


def get_upload_detail(
    db: Session, business: Business, upload_id: int
) -> Dict[str, Any]:
    """Return full upload metadata plus raw and cleaned preview slices."""
    upload = get_owned_upload(db, business, upload_id)

    raw_rows = db.scalars(
        select(RawTransaction)
        .where(
            RawTransaction.upload_id == upload.id,
            RawTransaction.business_id == business.id,
        )
        .order_by(RawTransaction.row_number.asc())
        .limit(15)
    ).all()

    cleaned_rows = db.scalars(
        select(CleanedTransaction)
        .where(
            CleanedTransaction.upload_id == upload.id,
            CleanedTransaction.business_id == business.id,
        )
        .order_by(CleanedTransaction.raw_row_number.asc())
        .limit(15)
    ).all()

    return {
        "upload": upload,
        "raw_preview": [
            {"row_number": r.row_number, **r.raw_payload} for r in raw_rows
        ],
        "cleaned_preview": [
            _serialize_cleaned_row(c) for c in cleaned_rows
        ],
    }


def _serialize_cleaned_row(c: CleanedTransaction) -> Dict[str, Any]:
    """Format CleanedTransaction ORM instance for API responses."""
    return {
        "id": c.id,
        "raw_row_number": c.raw_row_number,
        "InvoiceNo": c.invoice_no,
        "StockCode": c.stock_code,
        "Description": c.description,
        "Quantity": c.quantity,
        "InvoiceDate": c.invoice_date.isoformat() if c.invoice_date else None,
        "UnitPrice": float(c.unit_price) if c.unit_price is not None else None,
        "LineTotal": float(c.line_total) if c.line_total is not None else None,
        "CustomerID": c.customer_id,
        "Country": c.country,
        "record_status": c.record_status,
        "is_cancellation": c.is_cancellation,
        "is_duplicate": c.is_duplicate,
        "is_missing_customer_id": c.is_missing_customer_id,
        "issue_flags": c.issue_flags,
        "cleaning_notes": c.cleaning_notes,
    }


def get_paginated_upload_records(
    db: Session,
    business: Business,
    upload_id: int,
    dataset: str,
    record_status: Optional[str] = None,
    limit: int = 25,
    offset: int = 0,
) -> Dict[str, Any]:
    """Return paginated raw original rows or cleaned categorized rows."""
    upload = get_owned_upload(db, business, upload_id)

    if dataset == "raw":
        total_count = int(
            db.scalar(
                select(func.count(RawTransaction.id)).where(
                    RawTransaction.upload_id == upload.id,
                    RawTransaction.business_id == business.id,
                )
            )
            or 0
        )
        rows = db.scalars(
            select(RawTransaction)
            .where(
                RawTransaction.upload_id == upload.id,
                RawTransaction.business_id == business.id,
            )
            .order_by(RawTransaction.row_number.asc())
            .offset(offset)
            .limit(limit)
        ).all()
        records = [{"row_number": r.row_number, **r.raw_payload} for r in rows]
    else:
        filters = [
            CleanedTransaction.upload_id == upload.id,
            CleanedTransaction.business_id == business.id,
        ]
        if record_status:
            filters.append(CleanedTransaction.record_status == record_status)

        total_count = int(
            db.scalar(select(func.count(CleanedTransaction.id)).where(*filters)) or 0
        )
        rows = db.scalars(
            select(CleanedTransaction)
            .where(*filters)
            .order_by(CleanedTransaction.raw_row_number.asc())
            .offset(offset)
            .limit(limit)
        ).all()
        records = [_serialize_cleaned_row(c) for c in rows]

    return {
        "upload_id": upload.id,
        "dataset": dataset,
        "record_status_filter": record_status,
        "total_count": total_count,
        "limit": limit,
        "offset": offset,
        "records": records,
    }


def get_original_file_download(
    db: Session, business: Business, upload_id: int
) -> Tuple[str, str]:
    """Return validated filesystem path and original filename for secure download."""
    upload = get_owned_upload(db, business, upload_id)
    if not upload.original_file_path:
        raise FileValidationError("Original file path not recorded for this upload.")
    safe_path = ensure_safe_download_path(
        upload.original_file_path, settings.UPLOAD_STORAGE_DIR
    )
    return str(safe_path), upload.file_name
