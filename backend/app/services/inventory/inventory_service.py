"""Inventory persistence, CSV ingestion, intelligence orchestration, and CSV export."""

import io
from decimal import Decimal
from typing import Any, Dict, List, Optional

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.inventory import Inventory
from app.models.product import Product
from app.schemas.inventory import InventoryUpdateRequest, InventoryUpsertRequest
from app.services.inventory.inventory_csv import (
    parse_inventory_upload,
    parse_inventory_upload_from_path,
)
from app.services.inventory.inventory_engine import evaluate_inventory_records


class InventoryNotFoundError(LookupError):
    """Raised when an inventory item does not exist for the owned business."""


def list_catalog_skus(db: Session, business_id: int) -> List[Dict[str, Any]]:
    """Return all known SKUs in the business catalog along with tracking status."""
    products = db.scalars(
        select(Product)
        .options(selectinload(Product.inventory))
        .where(Product.business_id == business_id)
        .order_by(Product.product_name.asc(), Product.sku.asc())
    ).all()

    return [
        {
            "product_id": p.id,
            "sku": p.sku,
            "product_name": p.product_name,
            "selling_price": float(p.selling_price),
            "has_inventory": p.inventory is not None,
        }
        for p in products
    ]


def _get_or_create_product(
    db: Session,
    business_id: int,
    sku: str,
    product_name: Optional[str],
    category: Optional[str],
    selling_price: Optional[Decimal],
) -> Product:
    """Lookup existing business product by SKU or create a new catalog entry."""
    product = db.scalar(
        select(Product).where(
            Product.business_id == business_id,
            Product.sku == sku,
        )
    )
    if product is not None:
        if product_name and not product.product_name:
            product.product_name = product_name[:200]
        return product

    product = Product(
        business_id=business_id,
        sku=sku[:100],
        product_name=(product_name or sku)[:200],
        category=(category or "Retail")[:120],
        selling_price=selling_price if selling_price is not None else Decimal("0.00"),
    )
    db.add(product)
    db.flush()
    return product


def upsert_inventory_item(
    db: Session, business_id: int, payload: InventoryUpsertRequest
) -> Dict[str, Any]:
    """Create or update a manual inventory record and return evaluated dashboard item."""
    product = _get_or_create_product(
        db=db,
        business_id=business_id,
        sku=payload.sku,
        product_name=payload.product_name,
        category=payload.category,
        selling_price=payload.selling_price,
    )

    inv = db.scalar(
        select(Inventory).where(
            Inventory.business_id == business_id,
            Inventory.product_id == product.id,
        )
    )
    if inv is None:
        inv = Inventory(
            business_id=business_id,
            product_id=product.id,
            opening_stock=payload.opening_stock,
            current_stock=payload.current_stock,
            minimum_stock=payload.minimum_stock,
            lead_time_days=payload.lead_time_days,
            safety_stock_override=payload.safety_stock_override,
            reorder_quantity=payload.reorder_quantity,
            unit_cost=payload.unit_cost,
            supplier_name=payload.supplier_name,
            supplier_contact=payload.supplier_contact,
            data_source="manual",
            stock_as_of_date=payload.stock_as_of_date,
        )
        db.add(inv)
    else:
        inv.opening_stock = payload.opening_stock
        inv.current_stock = payload.current_stock
        inv.minimum_stock = payload.minimum_stock
        inv.lead_time_days = payload.lead_time_days
        inv.safety_stock_override = payload.safety_stock_override
        inv.reorder_quantity = payload.reorder_quantity
        inv.unit_cost = payload.unit_cost
        inv.supplier_name = payload.supplier_name
        inv.supplier_contact = payload.supplier_contact
        inv.data_source = "manual"
        inv.stock_as_of_date = payload.stock_as_of_date

    db.commit()
    db.refresh(inv)
    dashboard = evaluate_inventory_records(db, business_id, [inv])
    return dashboard["items"][0]


def update_inventory_item(
    db: Session,
    business_id: int,
    inventory_id: int,
    payload: InventoryUpdateRequest,
) -> Dict[str, Any]:
    """Update an existing owned inventory record."""
    inv = db.scalar(
        select(Inventory)
        .options(selectinload(Inventory.product))
        .where(
            Inventory.id == inventory_id,
            Inventory.business_id == business_id,
        )
    )
    if inv is None:
        raise InventoryNotFoundError("Inventory record not found or access denied.")

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(inv, field, value)
    inv.data_source = "manual"

    db.commit()
    db.refresh(inv)
    dashboard = evaluate_inventory_records(db, business_id, [inv])
    return dashboard["items"][0]


def delete_inventory_item(db: Session, business_id: int, inventory_id: int) -> None:
    """Delete an owned inventory record."""
    inv = db.scalar(
        select(Inventory).where(
            Inventory.id == inventory_id,
            Inventory.business_id == business_id,
        )
    )
    if inv is None:
        raise InventoryNotFoundError("Inventory record not found or access denied.")
    db.delete(inv)
    db.commit()


def import_inventory_file_from_temp(
    db: Session, business_id: int, safe_filename: str, temp_path: Any, ext: str
) -> Dict[str, Any]:
    """Parse a streamed inventory temp file, upsert into DB, and clean up temp file."""
    try:
        parsed = parse_inventory_upload_from_path(str(temp_path), ext)
        return _persist_parsed_inventory(db, business_id, safe_filename, parsed)
    finally:
        temp_path.unlink(missing_ok=True)


def import_inventory_file(
    db: Session, business_id: int, filename: str, content: bytes
) -> Dict[str, Any]:
    """Parse an uploaded inventory CSV/Excel snapshot and upsert into MySQL."""
    parsed = parse_inventory_upload(filename=filename, content=content)
    return _persist_parsed_inventory(db, business_id, filename, parsed)


def _persist_parsed_inventory(
    db: Session, business_id: int, filename: str, parsed: Dict[str, Any]
) -> Dict[str, Any]:
    created_count = 0
    updated_count = 0

    for row in parsed["parsed_rows"]:
        product = _get_or_create_product(
            db=db,
            business_id=business_id,
            sku=row["sku"],
            product_name=row["product_name"],
            category=row["category"],
            selling_price=row["selling_price"],
        )

        inv = db.scalar(
            select(Inventory).where(
                Inventory.business_id == business_id,
                Inventory.product_id == product.id,
            )
        )
        if inv is None:
            inv = Inventory(
                business_id=business_id,
                product_id=product.id,
                opening_stock=row["opening_stock"],
                current_stock=row["current_stock"],
                minimum_stock=row["minimum_stock"],
                lead_time_days=row["lead_time_days"],
                safety_stock_override=row["safety_stock_override"],
                reorder_quantity=row["reorder_quantity"],
                unit_cost=row["unit_cost"],
                supplier_name=row["supplier_name"],
                supplier_contact=row["supplier_contact"],
                data_source="csv_upload",
                stock_as_of_date=row["stock_as_of_date"],
            )
            db.add(inv)
            created_count += 1
        else:
            inv.opening_stock = row["opening_stock"]
            inv.current_stock = row["current_stock"]
            inv.minimum_stock = row["minimum_stock"]
            inv.lead_time_days = row["lead_time_days"]
            inv.safety_stock_override = row["safety_stock_override"]
            inv.reorder_quantity = row["reorder_quantity"]
            inv.unit_cost = row["unit_cost"]
            inv.supplier_name = row["supplier_name"]
            inv.supplier_contact = row["supplier_contact"]
            inv.data_source = "csv_upload"
            inv.stock_as_of_date = row["stock_as_of_date"]
            updated_count += 1

    db.commit()
    return {
        "business_id": business_id,
        "file_name": filename,
        "rows_processed": parsed["rows_processed"],
        "created_count": created_count,
        "updated_count": updated_count,
        "skipped_count": parsed["skipped_count"],
        "warnings": parsed["warnings"],
    }


def _apply_item_filters(
    items: List[Dict[str, Any]],
    search: Optional[str],
    status_filter: Optional[str],
    sort_by: str,
    sort_dir: str,
) -> List[Dict[str, Any]]:
    """Filter and sort evaluated inventory items cleanly."""
    filtered = items
    if status_filter:
        if status_filter in {"out_of_stock", "low_stock", "excess_stock", "healthy"}:
            filtered = [i for i in filtered if i["stock_status"] == status_filter]
        elif status_filter in {"slow_moving", "dead_stock"}:
            filtered = [i for i in filtered if i["movement_status"] == status_filter]
        elif status_filter == "needs_reorder":
            filtered = [i for i in filtered if i["needs_reorder"]]

    if search:
        q = search.strip().lower()
        filtered = [
            i
            for i in filtered
            if q in i["sku"].lower()
            or q in i["product_name"].lower()
            or q in (i["supplier_name"] or "").lower()
        ]

    allowed_sort = {
        "sku",
        "product_name",
        "current_stock",
        "reorder_point",
        "avg_daily_demand",
        "days_of_supply",
        "recommended_reorder_qty",
        "inventory_turnover",
    }
    key = sort_by if sort_by in allowed_sort else "current_stock"
    reverse = sort_dir.lower() == "desc"

    def _sort_key(item: Dict[str, Any]) -> Any:
        val = item.get(key)
        if val is None:
            return (-1 if reverse else float("inf")) if key != "sku" and key != "product_name" else ""
        return val.lower() if isinstance(val, str) else val

    return sorted(filtered, key=_sort_key, reverse=reverse)


def get_inventory_dashboard(
    db: Session,
    business_id: int,
    *,
    search: Optional[str] = None,
    status_filter: Optional[str] = None,
    sort_by: str = "current_stock",
    sort_dir: str = "asc",
) -> Dict[str, Any]:
    """Return full inventory intelligence overview plus filtered item list."""
    rows = list(
        db.scalars(
            select(Inventory)
            .options(selectinload(Inventory.product))
            .where(Inventory.business_id == business_id)
            .order_by(Inventory.id.asc())
        ).all()
    )
    dashboard = evaluate_inventory_records(db, business_id, rows)
    dashboard["items"] = _apply_item_filters(
        dashboard["items"],
        search=search,
        status_filter=status_filter,
        sort_by=sort_by,
        sort_dir=sort_dir,
    )
    return dashboard


def export_inventory_report_csv(
    db: Session,
    business_id: int,
    *,
    search: Optional[str] = None,
    status_filter: Optional[str] = None,
) -> bytes:
    """Export evaluated inventory intelligence and replenishment report as CSV."""
    dashboard = get_inventory_dashboard(
        db, business_id, search=search, status_filter=status_filter
    )
    items = dashboard["items"]
    export_cols = [
        "sku",
        "product_name",
        "opening_stock",
        "current_stock",
        "minimum_stock",
        "effective_lead_time_days",
        "is_lead_time_assumed",
        "avg_daily_demand",
        "safety_stock",
        "safety_stock_source",
        "reorder_point",
        "days_of_supply",
        "stock_status",
        "movement_status",
        "unit_cost",
        "inventory_value",
        "inventory_turnover",
        "needs_reorder",
        "recommended_reorder_qty",
        "reorder_priority",
        "supplier_name",
        "supplier_contact",
        "data_source",
    ]
    buf = io.StringIO()
    if not items:
        pd.DataFrame(columns=export_cols).to_csv(buf, index=False)
    else:
        pd.DataFrame(items)[export_cols].to_csv(buf, index=False)
    return buf.getvalue().encode("utf-8")
