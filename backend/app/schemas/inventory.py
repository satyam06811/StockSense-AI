"""Pydantic schemas for Phase 8 Smart Inventory Intelligence."""

from datetime import date, datetime
from decimal import Decimal
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


class InventoryUpsertRequest(BaseModel):
    """Manual inventory creation or update payload."""

    sku: str = Field(..., min_length=1, max_length=100)
    product_name: Optional[str] = Field(default=None, max_length=200)
    category: Optional[str] = Field(default="Retail", max_length=120)
    selling_price: Optional[Decimal] = Field(default=None, ge=0)
    opening_stock: int = Field(default=0, ge=0)
    current_stock: int = Field(..., ge=0)
    minimum_stock: int = Field(default=0, ge=0)
    lead_time_days: Optional[int] = Field(default=None, ge=1, le=365)
    safety_stock_override: Optional[int] = Field(default=None, ge=0)
    reorder_quantity: Optional[int] = Field(default=None, ge=1)
    unit_cost: Optional[Decimal] = Field(default=None, ge=0)
    supplier_name: Optional[str] = Field(default=None, max_length=180)
    supplier_contact: Optional[str] = Field(default=None, max_length=180)
    stock_as_of_date: Optional[date] = None

    @field_validator("sku")
    @classmethod
    def clean_sku(cls, val: str) -> str:
        cleaned = val.strip()
        if not cleaned:
            raise ValueError("SKU cannot be blank.")
        return cleaned


class InventoryUpdateRequest(BaseModel):
    """Partial update payload for an existing inventory record."""

    opening_stock: Optional[int] = Field(default=None, ge=0)
    current_stock: Optional[int] = Field(default=None, ge=0)
    minimum_stock: Optional[int] = Field(default=None, ge=0)
    lead_time_days: Optional[int] = Field(default=None, ge=1, le=365)
    safety_stock_override: Optional[int] = Field(default=None, ge=0)
    reorder_quantity: Optional[int] = Field(default=None, ge=1)
    unit_cost: Optional[Decimal] = Field(default=None, ge=0)
    supplier_name: Optional[str] = Field(default=None, max_length=180)
    supplier_contact: Optional[str] = Field(default=None, max_length=180)
    stock_as_of_date: Optional[date] = None


class CatalogSkuOption(BaseModel):
    """Product SKU from business catalog available for stock tracking."""

    product_id: int
    sku: str
    product_name: str
    selling_price: float
    has_inventory: bool


class InventoryIntelligenceItem(BaseModel):
    """Evaluated stock health, ROP, safety stock, turnover, and movement status."""

    inventory_id: int
    product_id: int
    sku: str
    product_name: str
    category: Optional[str] = None
    selling_price: float
    opening_stock: int
    current_stock: int
    minimum_stock: int
    lead_time_days: Optional[int] = None
    effective_lead_time_days: int
    is_lead_time_assumed: bool
    avg_daily_demand: float
    demand_std_dev: float
    sales_units_observed: int
    sales_span_days: int
    is_demand_available: bool
    safety_stock: int
    safety_stock_source: Literal["user_configured", "calculated_from_demand"]
    reorder_point: int
    reorder_point_formula: str
    days_of_supply: Optional[float] = None
    stock_status: Literal["out_of_stock", "low_stock", "excess_stock", "healthy"]
    movement_status: Literal[
        "normal", "slow_moving", "dead_stock", "insufficient_history"
    ]
    movement_note: str
    unit_cost: Optional[float] = None
    inventory_value: Optional[float] = None
    inventory_turnover: Optional[float] = None
    turnover_note: str
    needs_reorder: bool
    recommended_reorder_qty: int
    reorder_priority: Optional[Literal["critical", "high", "medium"]] = None
    supplier_name: Optional[str] = None
    supplier_contact: Optional[str] = None
    reorder_quantity_configured: Optional[int] = None
    data_source: str
    stock_as_of_date: Optional[date] = None
    updated_at: datetime


class InventorySummaryKpis(BaseModel):
    """Aggregate stock monitoring KPIs."""

    total_tracked_skus: int
    total_units_on_hand: int
    out_of_stock_count: int
    low_stock_count: int
    excess_stock_count: int
    healthy_stock_count: int
    slow_moving_count: int
    dead_stock_count: int
    reorder_needed_count: int
    total_inventory_cost_value: Optional[float] = None
    skus_with_cost_data: int
    skus_with_assumed_lead_time: int


class InventoryDashboardResponse(BaseModel):
    """Complete Phase 8 Inventory Intelligence overview."""

    business_id: int
    has_inventory: bool
    assumed_lead_time_default_days: int
    assumptions_notice: List[str] = Field(default_factory=list)
    summary: InventorySummaryKpis
    alerts: List[InventoryIntelligenceItem] = Field(default_factory=list)
    replenishment_recommendations: List[InventoryIntelligenceItem] = Field(
        default_factory=list
    )
    items: List[InventoryIntelligenceItem] = Field(default_factory=list)


class InventoryCsvUploadResponse(BaseModel):
    """Summary returned after uploading an inventory CSV or Excel snapshot."""

    business_id: int
    file_name: str
    rows_processed: int
    created_count: int
    updated_count: int
    skipped_count: int
    warnings: List[str] = Field(default_factory=list)
