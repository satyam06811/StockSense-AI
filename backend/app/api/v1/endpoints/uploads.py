"""Protected API endpoints for retail dataset uploads, quality analysis, and cleaning."""

from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_owned_business
from app.core.config import settings
from app.models.business import Business
from app.schemas.upload import (
    CleaningDecisionsRequest,
    CleaningExecutionResponse,
    ColumnMappingRequest,
    PaginatedRecordsResponse,
    QualityReportResponse,
    UploadDetailResponse,
    UploadHistoryItem,
    UploadPreviewResponse,
)
from app.services.data_processing import (
    CleaningDecisions,
    ColumnMappingError,
    FileTooLargeError,
    FileValidationError,
    stream_upload_to_temp_file,
)
from app.services.upload_service import (
    UploadNotFoundError,
    UploadStateError,
    analyze_upload_quality,
    apply_cleaning_and_persist,
    create_upload_and_inspect_from_temp,
    get_original_file_download,
    get_paginated_upload_records,
    get_upload_detail,
    list_upload_history,
)

router = APIRouter()


@router.post(
    "",
    response_model=UploadPreviewResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload CSV, XLSX, or XLS retail dataset and preview columns",
)
async def upload_dataset(
    file: UploadFile = File(...),
    business: Business = Depends(get_owned_business),
    db: Session = Depends(get_db),
) -> UploadPreviewResponse:
    """Stream-validate file format/size, store raw file & rows, and suggest mappings."""
    try:
        temp_path, safe_name, ext, total_bytes = await stream_upload_to_temp_file(
            upload_file=file,
            max_size_mb=settings.MAX_UPLOAD_SIZE_MB,
        )
        result = create_upload_and_inspect_from_temp(
            db=db,
            business=business,
            temp_path=temp_path,
            safe_name=safe_name,
            ext=ext,
            file_size_bytes=total_bytes,
        )
    except FileTooLargeError as exc:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=str(exc),
        ) from exc
    except FileValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    return UploadPreviewResponse(**result)


@router.post(
    "/{upload_id}/analyze",
    response_model=QualityReportResponse,
    summary="Validate column mapping and generate data quality report",
)
def analyze_dataset(
    upload_id: int,
    payload: ColumnMappingRequest,
    business: Business = Depends(get_owned_business),
    db: Session = Depends(get_db),
) -> QualityReportResponse:
    """Map columns to standard retail fields and inspect data quality issues."""
    try:
        result = analyze_upload_quality(
            db=db,
            business=business,
            upload_id=upload_id,
            mapping=payload.mapping,
        )
    except UploadNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc
    except (ColumnMappingError, FileValidationError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc

    return QualityReportResponse(**result)


@router.post(
    "/{upload_id}/clean",
    response_model=CleaningExecutionResponse,
    summary="Execute user-reviewed cleaning rules and store processed data",
)
def clean_dataset(
    upload_id: int,
    payload: CleaningDecisionsRequest,
    business: Business = Depends(get_owned_business),
    db: Session = Depends(get_db),
) -> CleaningExecutionResponse:
    """Apply cleaning decisions with full audit logging and separate raw/cleaned persistence."""
    decisions = CleaningDecisions(
        duplicate_strategy=payload.duplicate_strategy,
        cancellation_strategy=payload.cancellation_strategy,
        negative_non_cancel_strategy=payload.negative_non_cancel_strategy,
        zero_quantity_price_strategy=payload.zero_quantity_price_strategy,
        missing_customer_strategy=payload.missing_customer_strategy,
        invalid_date_strategy=payload.invalid_date_strategy,
        normalize_text=payload.normalize_text,
    )
    try:
        result = apply_cleaning_and_persist(
            db=db,
            business=business,
            upload_id=upload_id,
            decisions=decisions,
        )
    except UploadNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc
    except (UploadStateError, ColumnMappingError, FileValidationError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc

    return CleaningExecutionResponse(**result)


@router.get(
    "",
    response_model=List[UploadHistoryItem],
    summary="List upload history for the selected business",
)
def get_uploads(
    business: Business = Depends(get_owned_business),
    db: Session = Depends(get_db),
) -> List[UploadHistoryItem]:
    """Return upload audit history scoped strictly to the authenticated user's business."""
    uploads = list_upload_history(db=db, business=business)
    return [UploadHistoryItem.model_validate(item) for item in uploads]


@router.get(
    "/{upload_id}",
    response_model=UploadDetailResponse,
    summary="Get full details, quality report, and previews for an upload",
)
def get_upload(
    upload_id: int,
    business: Business = Depends(get_owned_business),
    db: Session = Depends(get_db),
) -> UploadDetailResponse:
    """Retrieve stored quality report, cleaning log, and raw/cleaned previews."""
    try:
        detail = get_upload_detail(db=db, business=business, upload_id=upload_id)
    except UploadNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc

    upload_item = UploadHistoryItem.model_validate(detail["upload"])
    return UploadDetailResponse(
        **upload_item.model_dump(),
        detected_columns_json=detail["upload"].detected_columns_json,
        column_mapping_json=detail["upload"].column_mapping_json,
        quality_report_json=detail["upload"].quality_report_json,
        cleaning_decisions_json=detail["upload"].cleaning_decisions_json,
        cleaning_log_json=detail["upload"].cleaning_log_json,
        raw_preview=detail["raw_preview"],
        cleaned_preview=detail["cleaned_preview"],
    )


@router.get(
    "/{upload_id}/records",
    response_model=PaginatedRecordsResponse,
    summary="Inspect original raw rows or cleaned categorized rows",
)
def get_upload_records(
    upload_id: int,
    dataset: Literal["raw", "cleaned"] = Query(default="cleaned"),
    record_status: Optional[
        Literal["ordinary_sale", "cancellation", "duplicate_flagged", "quarantined"]
    ] = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    business: Business = Depends(get_owned_business),
    db: Session = Depends(get_db),
) -> PaginatedRecordsResponse:
    """Browse either raw uploaded records or cleaned/quarantined records separately."""
    try:
        payload = get_paginated_upload_records(
            db=db,
            business=business,
            upload_id=upload_id,
            dataset=dataset,
            record_status=record_status,
            limit=limit,
            offset=offset,
        )
    except UploadNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc

    return PaginatedRecordsResponse(**payload)


@router.get(
    "/{upload_id}/download-original",
    summary="Securely download the original untouched uploaded file",
)
def download_original_file(
    upload_id: int,
    business: Business = Depends(get_owned_business),
    db: Session = Depends(get_db),
) -> FileResponse:
    """Download the original uploaded file after verifying business ownership."""
    try:
        file_path, file_name = get_original_file_download(
            db=db, business=business, upload_id=upload_id
        )
    except UploadNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc
    except FileValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc

    return FileResponse(path=file_path, filename=file_name)
