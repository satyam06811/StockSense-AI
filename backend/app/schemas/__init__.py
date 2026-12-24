"""Pydantic schemas package."""

from app.schemas.analytics import (
    AnalyticsFilterOptionsResponse,
    BusinessInsightsResponse,
    CancellationAnalysisResponse,
    CountryAnalyticsResponse,
    ProductAnalyticsResponse,
    SalesSummaryResponse,
    SalesTrendsResponse,
    SeasonalityResponse,
)
from app.schemas.auth import (
    BusinessSummary,
    LoginRequest,
    LogoutResponse,
    RegisterRequest,
    TokenResponse,
    UserResponse,
    UserWithBusinessesResponse,
)
from app.schemas.business import BusinessCreateRequest, BusinessResponse
from app.schemas.customer_intelligence import (
    CustomerIntelligenceOverviewResponse,
    CustomerListResponse,
    CustomerRfmRecord,
)
from app.schemas.forecasting import (
    DemandForecastResponse,
    ForecastProductsResponse,
)
from app.schemas.inventory import (
    CatalogSkuOption,
    InventoryCsvUploadResponse,
    InventoryDashboardResponse,
    InventoryIntelligenceItem,
    InventoryUpdateRequest,
    InventoryUpsertRequest,
)
from app.schemas.health import (
    DatabaseStatus,
    HealthResponse,
    ModuleStatus,
    SystemModulesResponse,
)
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

__all__ = [
    "BusinessSummary",
    "LoginRequest",
    "LogoutResponse",
    "RegisterRequest",
    "TokenResponse",
    "UserResponse",
    "UserWithBusinessesResponse",
    "BusinessCreateRequest",
    "BusinessResponse",
    "DatabaseStatus",
    "HealthResponse",
    "ModuleStatus",
    "SystemModulesResponse",
    "CleaningDecisionsRequest",
    "CleaningExecutionResponse",
    "ColumnMappingRequest",
    "PaginatedRecordsResponse",
    "QualityReportResponse",
    "UploadDetailResponse",
    "UploadHistoryItem",
    "UploadPreviewResponse",
    "AnalyticsFilterOptionsResponse",
    "BusinessInsightsResponse",
    "CancellationAnalysisResponse",
    "CountryAnalyticsResponse",
    "ProductAnalyticsResponse",
    "SalesSummaryResponse",
    "SalesTrendsResponse",
    "SeasonalityResponse",
    "CustomerIntelligenceOverviewResponse",
    "CustomerListResponse",
    "CustomerRfmRecord",
    "DemandForecastResponse",
    "ForecastProductsResponse",
    "CatalogSkuOption",
    "InventoryCsvUploadResponse",
    "InventoryDashboardResponse",
    "InventoryIntelligenceItem",
    "InventoryUpdateRequest",
    "InventoryUpsertRequest",
]
