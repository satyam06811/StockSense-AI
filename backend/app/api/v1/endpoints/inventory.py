"""Protected Smart Inventory Intelligence API endpoints."""

from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_owned_business
from app.core.config import settings
from app.models.business import Business
from app.schemas.inventory import (
    CatalogSkuOption,
    InventoryCsvUploadResponse,
    InventoryDashboardResponse,
    InventoryIntelligenceItem,
    InventoryUpdateRequest,
    InventoryUpsertRequest,
)
from app.services.data_processing.file_loader import (
    FileTooLargeError,
    FileValidationError,
    stream_upload_to_temp_file,
)
from app.services.inventory import (
    InventoryNotFoundError,
    delete_inventory_item,
    export_inventory_report_csv,
    get_inventory_dashboard,
    import_inventory_file_from_temp,
    list_catalog_skus,
    update_inventory_item,
    upsert_inventory_item,
)

router = APIRouter()


@router.get(
    "",
    response_model=InventoryDashboardResponse,
    summary="Get inventory intelligence summary, alerts, recommendations, and stock table",
)
def read_inventory_dashboard(
    search: Optional[str] = Query(default=None),
    status_filter: Optional[
        Literal[
            "out_of_stock",
            "low_stock",
            "excess_stock",
            "healthy",
            "slow_moving",
            "dead_stock",
            "needs_reorder",
        ]
    ] = Query(default=None),
    sort_by: Literal[
        "sku",
        "product_name",
        "current_stock",
        "reorder_point",
        "avg_daily_demand",
        "days_of_supply",
        "recommended_reorder_qty",
        "inventory_turnover",
    ] = Query(default="current_stock"),
    sort_dir: Literal["asc", "desc"] = Query(default="asc"),
    business: Business = Depends(get_owned_business),
    db: Session = Depends(get_db),
) -> InventoryDashboardResponse:
    """Compute live ROP, safety stock, turnover, movement status, and reorder alerts."""
    payload = get_inventory_dashboard(
        db=db,
        business_id=business.id,
        search=search,
        status_filter=status_filter,
        sort_by=sort_by,
        sort_dir=sort_dir,
    )
    return InventoryDashboardResponse(**payload)


@router.get(
    "/catalog-skus",
    response_model=List[CatalogSkuOption],
    summary="List known business catalog SKUs for manual stock entry",
)
def read_catalog_skus(
    business: Business = Depends(get_owned_business),
    db: Session = Depends(get_db),
) -> List[CatalogSkuOption]:
    """Return products known from sales uploads or inventory entries."""
    return [CatalogSkuOption(**item) for item in list_catalog_skus(db, business.id)]


@router.post(
    "/items",
    response_model=InventoryIntelligenceItem,
    status_code=status.HTTP_201_CREATED,
    summary="Create or update a manual inventory record",
)
def create_or_update_inventory_item(
    payload: InventoryUpsertRequest,
    business: Business = Depends(get_owned_business),
    db: Session = Depends(get_db),
) -> InventoryIntelligenceItem:
    """Persist manual stock quantities, lead time, cost, and supplier info in MySQL."""
    item = upsert_inventory_item(db, business.id, payload)
    return InventoryIntelligenceItem(**item)


@router.put(
    "/items/{inventory_id}",
    response_model=InventoryIntelligenceItem,
    summary="Update an existing inventory record",
)
def edit_inventory_item(
    inventory_id: int,
    payload: InventoryUpdateRequest,
    business: Business = Depends(get_owned_business),
    db: Session = Depends(get_db),
) -> InventoryIntelligenceItem:
    """Update stock levels or supplier settings for an owned inventory row."""
    try:
        item = update_inventory_item(db, business.id, inventory_id, payload)
    except InventoryNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc
    return InventoryIntelligenceItem(**item)


@router.delete(
    "/items/{inventory_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an inventory record",
)
def remove_inventory_item(
    inventory_id: int,
    business: Business = Depends(get_owned_business),
    db: Session = Depends(get_db),
) -> Response:
    """Remove an inventory record belonging to the owned business."""
    try:
        delete_inventory_item(db, business.id, inventory_id)
    except InventoryNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/upload",
    response_model=InventoryCsvUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload an inventory CSV or Excel snapshot",
)
async def upload_inventory_snapshot(
    file: UploadFile = File(...),
    business: Business = Depends(get_owned_business),
    db: Session = Depends(get_db),
) -> InventoryCsvUploadResponse:
    """Stream-validate and import an inventory CSV/XLSX/XLS file into MySQL."""
    try:
        temp_path, safe_name, ext, _total_bytes = await stream_upload_to_temp_file(
            upload_file=file,
            max_size_mb=settings.MAX_UPLOAD_SIZE_MB,
        )
        result = import_inventory_file_from_temp(
            db=db,
            business_id=business.id,
            safe_filename=safe_name,
            temp_path=temp_path,
            ext=ext,
        )
    except FileTooLargeError as exc:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=str(exc),
        ) from exc
    except FileValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc
    return InventoryCsvUploadResponse(**result)


@router.get(
    "/export",
    summary="Export evaluated inventory intelligence report as CSV",
)
def export_inventory_report(
    search: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None),
    business: Business = Depends(get_owned_business),
    db: Session = Depends(get_db),
) -> Response:
    """Download evaluated inventory status, ROP, and reorder recommendations as CSV."""
    csv_bytes = export_inventory_report_csv(
        db=db,
        business_id=business.id,
        search=search,
        status_filter=status_filter,
    )
    return Response(
        content=csv_bytes,
        media_type="text/csv",
        headers={
            "Content-Disposition": (
                f'attachment; filename="stocksense_inventory_business_{business.id}.csv"'
            )
        },
    )
