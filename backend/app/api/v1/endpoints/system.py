"""Phase 1 system overview endpoints (placeholder module registry)."""

from fastapi import APIRouter

from app.schemas.health import ModuleStatus, SystemModulesResponse

router = APIRouter()

PHASE_1_MODULES = [
    ModuleStatus(
        id="data-upload",
        name="Data Ingestion & Validation",
        phase_status="active",
        description="CSV, XLSX, and XLS upload, data quality auditing, and cleaning engine active.",
    ),
    ModuleStatus(
        id="sales-analytics",
        name="Sales Analytics",
        phase_status="active",
        description="SQL & Pandas revenue, order, product, country, seasonality, and cancellation analytics active.",
    ),
    ModuleStatus(
        id="customer-intelligence",
        name="Customer Intelligence",
        phase_status="active",
        description="RFM scoring, K-Means segmentation, silhouette evaluation, and customer insights active.",
    ),
    ModuleStatus(
        id="demand-forecasting",
        name="Demand Forecasting",
        phase_status="active",
        description="Chronological Baseline, Random Forest, and XGBoost 7/30/60-day forecasting active.",
    ),
    ModuleStatus(
        id="inventory-intelligence",
        name="Inventory Intelligence",
        phase_status="active",
        description="Stock monitoring, ROP & safety stock formulas, alerts, turnover, and replenishment active.",
    ),
    ModuleStatus(
        id="reports",
        name="Automated Reports",
        phase_status="active",
        description="Executive sales, customer RFM, and inventory CSV exports active.",
    ),
]


@router.get("/modules", response_model=SystemModulesResponse, summary="List platform modules")
def list_system_modules() -> SystemModulesResponse:
    """Return platform module readiness metadata."""
    return SystemModulesResponse(
        phase="Phase 9 - Full-Stack Integration & QA",
        modules=PHASE_1_MODULES,
    )
