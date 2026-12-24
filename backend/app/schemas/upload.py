"""Pydantic schemas for Phase 3 data upload, mapping, quality report, and cleaning."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class UploadPreviewResponse(BaseModel):
    """Response returned immediately after initial file upload and parsing."""

    upload_id: int
    business_id: int
    file_name: str
    file_type: str
    file_size_bytes: int
    upload_status: str
    total_rows: int
    detected_columns: List[str]
    standard_fields: List[str]
    required_fields: List[str]
    suggested_mapping: Dict[str, Optional[str]]
    raw_preview: List[Dict[str, Any]]
    created_at: datetime


class ColumnMappingRequest(BaseModel):
    """User-confirmed mapping from detected columns to standard retail fields."""

    mapping: Dict[str, Optional[str]]


class MissingFieldStat(BaseModel):
    field: str
    missing_count: int
    missing_pct: float
    severity: str


class QualityReportResponse(BaseModel):
    """Comprehensive data quality analysis returned after mapping validation."""

    upload_id: int
    business_id: int
    file_name: str
    upload_status: str
    column_mapping: Dict[str, Optional[str]]
    quality_report: Dict[str, Any]


class CleaningDecisionsRequest(BaseModel):
    """User-reviewed cleaning decisions prior to committing processed records."""

    duplicate_strategy: Literal[
        "flag_and_exclude_from_sales", "keep_with_audit_flag"
    ] = "flag_and_exclude_from_sales"
    cancellation_strategy: Literal[
        "separate_as_cancellation", "quarantine_cancellations"
    ] = "separate_as_cancellation"
    negative_non_cancel_strategy: Literal[
        "quarantine_for_investigation", "flag_only_not_ordinary_sale"
    ] = "quarantine_for_investigation"
    zero_quantity_price_strategy: Literal[
        "quarantine_for_investigation", "flag_only_not_ordinary_sale"
    ] = "quarantine_for_investigation"
    missing_customer_strategy: Literal[
        "assign_guest_label", "keep_null_with_flag"
    ] = "assign_guest_label"
    invalid_date_strategy: Literal["quarantine_for_investigation"] = (
        "quarantine_for_investigation"
    )
    normalize_text: bool = True


class CleaningExecutionResponse(BaseModel):
    """Summary, transformation log, and cleaned sample after processing."""

    upload_id: int
    business_id: int
    file_name: str
    upload_status: str
    summary: Dict[str, int]
    cleaning_log: List[Dict[str, Any]]
    cleaned_preview: List[Dict[str, Any]]


class UploadHistoryItem(BaseModel):
    """Summary entry for MySQL upload history listings."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    business_id: int
    file_name: str
    file_type: Optional[str] = None
    file_size_bytes: Optional[int] = None
    upload_status: str
    total_rows: int
    ordinary_sales_rows: int
    cancellation_rows: int
    quarantined_rows: int
    duplicate_rows: int
    missing_customer_rows: int
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class UploadDetailResponse(UploadHistoryItem):
    """Full persisted metadata for an existing upload."""

    detected_columns_json: Optional[List[str]] = None
    column_mapping_json: Optional[Dict[str, Optional[str]]] = None
    quality_report_json: Optional[Dict[str, Any]] = None
    cleaning_decisions_json: Optional[Dict[str, Any]] = None
    cleaning_log_json: Optional[List[Dict[str, Any]]] = None
    raw_preview: List[Dict[str, Any]] = Field(default_factory=list)
    cleaned_preview: List[Dict[str, Any]] = Field(default_factory=list)


class PaginatedRecordsResponse(BaseModel):
    """Paginated view of either raw original rows or cleaned categorized rows."""

    upload_id: int
    dataset: Literal["raw", "cleaned"]
    record_status_filter: Optional[str] = None
    total_count: int
    limit: int
    offset: int
    records: List[Dict[str, Any]]
