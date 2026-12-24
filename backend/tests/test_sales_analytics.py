"""Phase 4 verification tests: all 17 analytics verified against manual calculations."""

import io
from pathlib import Path
from typing import Generator

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.api.deps import get_db
from app.core.config import settings
from app.db.base import Base
from app.main import app
from tests.auth_helpers import register_verified_user


@pytest.fixture()
def temp_storage_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(settings, "UPLOAD_STORAGE_DIR", str(upload_dir))
    return upload_dir


@pytest.fixture()
def test_db_session() -> Generator[Session, None, None]:
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(test_engine, "connect")
    def _enable_sqlite_fks(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=test_engine)
    TestingSessionLocal = sessionmaker(
        autocommit=False, autoflush=False, bind=test_engine
    )
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()


@pytest.fixture()
def client(
    test_db_session: Session, temp_storage_dir: Path
) -> Generator[TestClient, None, None]:
    def _override_get_db() -> Generator[Session, None, None]:
        yield test_db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _register_and_seed_dataset(client: TestClient) -> tuple[dict, int]:
    """Register a user, upload known transactions, and commit Phase 3 cleaning."""
    reg = register_verified_user(
        client,
        full_name="Analytics Owner",
        email="analytics@stocksense.ai",
        business_name="Verified Retail Analytics Co",
        password="Password123",
        accept_terms=True,
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    biz_id = reg.json()["user"]["businesses"][0]["id"]
    headers = {"Authorization": f"Bearer {token}"}

    # Manually verified dataset (9 rows -> 6 ordinary sale lines across 5 invoices)
    rows = [
        # INV-001 (2 lines, $60.00 total, Mon 2025-12-01, C01, UK)
        {
            "InvoiceNo": "INV-001",
            "StockCode": "SKU-A",
            "Description": "Alpha Mouse",
            "Quantity": "2",
            "InvoiceDate": "2025-12-01 10:00:00",
            "UnitPrice": "25.00",
            "CustomerID": "C01",
            "Country": "UK",
        },
        {
            "InvoiceNo": "INV-001",
            "StockCode": "SKU-B",
            "Description": "Beta Cable",
            "Quantity": "1",
            "InvoiceDate": "2025-12-01 10:00:00",
            "UnitPrice": "10.00",
            "CustomerID": "C01",
            "Country": "UK",
        },
        # INV-002 ($100.00, Mon 2025-12-08, missing CustomerID -> GUEST, UK)
        {
            "InvoiceNo": "INV-002",
            "StockCode": "SKU-A",
            "Description": "Alpha Mouse",
            "Quantity": "4",
            "InvoiceDate": "2025-12-08 14:00:00",
            "UnitPrice": "25.00",
            "CustomerID": "",
            "Country": "UK",
        },
        # INV-003 ($40.00, Thu 2026-01-15, C02, Germany)
        {
            "InvoiceNo": "INV-003",
            "StockCode": "SKU-C",
            "Description": "Gamma Stand",
            "Quantity": "1",
            "InvoiceDate": "2026-01-15 09:00:00",
            "UnitPrice": "40.00",
            "CustomerID": "C02",
            "Country": "Germany",
        },
        # INV-004 ($100.00, Tue 2026-02-10, C03, Germany)
        {
            "InvoiceNo": "INV-004",
            "StockCode": "SKU-A",
            "Description": "Alpha Mouse",
            "Quantity": "4",
            "InvoiceDate": "2026-02-10 16:00:00",
            "UnitPrice": "25.00",
            "CustomerID": "C03",
            "Country": "Germany",
        },
        # INV-005 ($100.00, Wed 2026-02-11, C01, France)
        {
            "InvoiceNo": "INV-005",
            "StockCode": "SKU-B",
            "Description": "Beta Cable",
            "Quantity": "10",
            "InvoiceDate": "2026-02-11 11:00:00",
            "UnitPrice": "10.00",
            "CustomerID": "C01",
            "Country": "France",
        },
        # Cancellation C001 (-2 x 25.00 = $50.00 impact; MUST be excluded from normal sales)
        {
            "InvoiceNo": "C001",
            "StockCode": "SKU-A",
            "Description": "Alpha Mouse",
            "Quantity": "-2",
            "InvoiceDate": "2026-02-12 12:00:00",
            "UnitPrice": "25.00",
            "CustomerID": "C01",
            "Country": "UK",
        },
        # Non-cancellation negative quantity (quarantined; MUST be excluded)
        {
            "InvoiceNo": "INV-999",
            "StockCode": "SKU-C",
            "Description": "Gamma Stand",
            "Quantity": "-1",
            "InvoiceDate": "2026-02-12 13:00:00",
            "UnitPrice": "40.00",
            "CustomerID": "C02",
            "Country": "Germany",
        },
        # Exact duplicate of INV-004 (duplicate_flagged; MUST be excluded)
        {
            "InvoiceNo": "INV-004",
            "StockCode": "SKU-A",
            "Description": "Alpha Mouse",
            "Quantity": "4",
            "InvoiceDate": "2026-02-10 16:00:00",
            "UnitPrice": "25.00",
            "CustomerID": "C03",
            "Country": "Germany",
        },
    ]

    csv_buf = io.StringIO()
    pd.DataFrame(rows).to_csv(csv_buf, index=False)

    up = client.post(
        f"/api/v1/businesses/{biz_id}/uploads",
        headers=headers,
        files={"file": ("verified_sales.csv", csv_buf.getvalue().encode("utf-8"), "text/csv")},
    )
    assert up.status_code == 201
    upload_id = up.json()["upload_id"]

    an = client.post(
        f"/api/v1/businesses/{biz_id}/uploads/{upload_id}/analyze",
        headers=headers,
        json={"mapping": up.json()["suggested_mapping"]},
    )
    assert an.status_code == 200

    cl = client.post(
        f"/api/v1/businesses/{biz_id}/uploads/{upload_id}/clean",
        headers=headers,
        json=an.json()["quality_report"]["recommended_decisions"],
    )
    assert cl.status_code == 200
    assert cl.json()["summary"]["ordinary_sales_rows"] == 6
    assert cl.json()["summary"]["cancellation_rows"] == 1

    return headers, biz_id


def test_all_17_sales_analytics_match_manual_calculations(client: TestClient) -> None:
    """Verify all 17 analytics endpoints against exact hand-calculated values."""
    headers, biz_id = _register_and_seed_dataset(client)
    base = f"/api/v1/businesses/{biz_id}/analytics/sales"

    # 1-6 & 11: Summary KPIs & Revenue Growth
    summary_res = client.get(f"{base}/summary", headers=headers)
    assert summary_res.status_code == 200
    summary = summary_res.json()
    assert summary["has_data"] is True
    kpis = summary["kpis"]
    assert kpis["total_revenue"] == 400.0
    assert kpis["total_orders"] == 5
    assert kpis["total_units_sold"] == 22
    assert kpis["unique_products"] == 3
    assert kpis["unique_customers"] == 3  # C01, C02, C03 (GUEST excluded)
    assert kpis["guest_orders"] == 1
    assert kpis["average_order_value"] == 80.0
    assert kpis["latest_period_revenue_growth_pct"] == 400.0
    assert kpis["overall_revenue_growth_pct"] == 25.0

    # 7. Daily Sales
    daily_res = client.get(f"{base}/trends?granularity=daily", headers=headers)
    assert daily_res.status_code == 200
    daily = daily_res.json()["series"]
    assert [(d["period"], d["revenue"]) for d in daily] == [
        ("2025-12-01", 60.0),
        ("2025-12-08", 100.0),
        ("2026-01-15", 40.0),
        ("2026-02-10", 100.0),
        ("2026-02-11", 100.0),
    ]

    # 8. Weekly Sales
    weekly_res = client.get(f"{base}/trends?granularity=weekly", headers=headers)
    assert weekly_res.status_code == 200
    weekly = weekly_res.json()["series"]
    assert [(w["period"], w["revenue"], w["units_sold"]) for w in weekly] == [
        ("2025-12-01", 60.0, 3),
        ("2025-12-08", 100.0, 4),
        ("2026-01-12", 40.0, 1),
        ("2026-02-09", 200.0, 14),
    ]

    # 9 & 11. Monthly Sales + SQL LAG() Growth
    monthly_res = client.get(f"{base}/trends?granularity=monthly", headers=headers)
    assert monthly_res.status_code == 200
    monthly = monthly_res.json()["series"]
    assert monthly == [
        {
            "period": "2025-12",
            "revenue": 160.0,
            "orders": 2,
            "units_sold": 7,
            "previous_revenue": None,
            "revenue_growth_pct": None,
        },
        {
            "period": "2026-01",
            "revenue": 40.0,
            "orders": 1,
            "units_sold": 1,
            "previous_revenue": 160.0,
            "revenue_growth_pct": -75.0,
        },
        {
            "period": "2026-02",
            "revenue": 200.0,
            "orders": 2,
            "units_sold": 14,
            "previous_revenue": 40.0,
            "revenue_growth_pct": 400.0,
        },
    ]

    # 10. Yearly Sales
    yearly_res = client.get(f"{base}/trends?granularity=yearly", headers=headers)
    assert yearly_res.status_code == 200
    yearly = yearly_res.json()["series"]
    assert yearly[0]["period"] == "2025" and yearly[0]["revenue"] == 160.0
    assert yearly[1]["period"] == "2026" and yearly[1]["revenue"] == 240.0
    assert yearly[1]["revenue_growth_pct"] == 50.0

    # 12, 13, 15: Top Selling, Least Selling, Product-wise Revenue
    prod_res = client.get(f"{base}/products", headers=headers)
    assert prod_res.status_code == 200
    prod = prod_res.json()
    assert prod["total_unique_products"] == 3
    assert [(p["stock_code"], p["units_sold"]) for p in prod["top_selling_products"]] == [
        ("SKU-B", 11),
        ("SKU-A", 10),
        ("SKU-C", 1),
    ]
    assert [(p["stock_code"], p["units_sold"]) for p in prod["least_selling_products"]] == [
        ("SKU-C", 1),
        ("SKU-A", 10),
        ("SKU-B", 11),
    ]
    assert [
        (p["stock_code"], p["revenue"], p["revenue_share_pct"])
        for p in prod["product_revenue_breakdown"]
    ] == [
        ("SKU-A", 250.0, 62.5),
        ("SKU-B", 110.0, 27.5),
        ("SKU-C", 40.0, 10.0),
    ]

    # 14. Country-wise Revenue
    country_res = client.get(f"{base}/countries", headers=headers)
    assert country_res.status_code == 200
    countries = country_res.json()["countries"]
    assert [(c["country"], c["revenue"], c["revenue_share_pct"]) for c in countries] == [
        ("UK", 160.0, 40.0),
        ("Germany", 140.0, 35.0),
        ("France", 100.0, 25.0),
    ]

    # 16. Sales Seasonality
    seas_res = client.get(f"{base}/seasonality", headers=headers)
    assert seas_res.status_code == 200
    seas = seas_res.json()
    assert seas["peak_month"] == "Feb"
    assert seas["peak_weekday"] == "Monday"
    feb_bucket = next(m for m in seas["by_month"] if m["label"] == "Feb")
    assert feb_bucket["seasonality_index"] == 1.5

    # 17. Cancellation Analysis (separated from normal sales)
    cancel_res = client.get(f"{base}/cancellations", headers=headers)
    assert cancel_res.status_code == 200
    cancel = cancel_res.json()
    assert cancel["total_cancellation_invoices"] == 1
    assert cancel["cancelled_units"] == 2
    assert cancel["cancelled_revenue_impact"] == 50.0
    assert cancel["ordinary_orders_count"] == 5
    assert cancel["cancellation_rate_pct"] == 16.67
    assert cancel["top_cancelled_products"][0]["stock_code"] == "SKU-A"

    # Phase 5: Business Insights endpoint
    insights_res = client.get(f"{base}/insights", headers=headers)
    assert insights_res.status_code == 200
    insights = insights_res.json()
    assert insights["has_data"] is True
    assert insights["best_month"]["period"] == "2026-02"
    assert insights["best_month"]["revenue"] == 200.0
    assert insights["best_day"]["revenue"] == 100.0
    assert insights["top_revenue_product"]["stock_code"] == "SKU-A"
    assert insights["top_volume_product"]["stock_code"] == "SKU-B"
    assert insights["sales_trend"]["direction"] == "upward"
    assert insights["sales_trend"]["overall_growth_pct"] == 25.0
    assert len(insights["unusual_changes"]) >= 1


def test_analytics_filters_empty_datasets_and_authorization(client: TestClient) -> None:
    """Verify date/product filters, empty business handling, invalid dates, and isolation."""
    headers, biz_id = _register_and_seed_dataset(client)
    base = f"/api/v1/businesses/{biz_id}/analytics/sales"

    # Product + Date range filter (only 2026 + SKU-A -> INV-004 only = $100.00)
    filtered = client.get(
        f"{base}/summary?start_date=2026-01-01&end_date=2026-12-31&stock_code=SKU-A",
        headers=headers,
    )
    assert filtered.status_code == 200
    assert filtered.json()["kpis"]["total_revenue"] == 100.0
    assert filtered.json()["kpis"]["total_orders"] == 1
    assert filtered.json()["kpis"]["total_units_sold"] == 4

    # Invalid date range rejected with HTTP 400
    bad_range = client.get(
        f"{base}/summary?start_date=2026-05-01&end_date=2026-01-01",
        headers=headers,
    )
    assert bad_range.status_code == 400

    # Empty dataset for a brand new user returns clean zeros without errors
    user_empty = register_verified_user(
        client,
        full_name="Empty Store Owner",
        email="empty@stocksense.ai",
        business_name="Fresh Store",
        password="Password123",
        accept_terms=True,
    ).json()
    empty_headers = {"Authorization": f"Bearer {user_empty['access_token']}"}
    empty_biz = user_empty["user"]["businesses"][0]["id"]

    empty_summary = client.get(
        f"/api/v1/businesses/{empty_biz}/analytics/sales/summary",
        headers=empty_headers,
    )
    assert empty_summary.status_code == 200
    assert empty_summary.json()["has_data"] is False
    assert empty_summary.json()["kpis"]["total_revenue"] == 0.0
    assert empty_summary.json()["kpis"]["average_order_value"] == 0.0

    empty_insights = client.get(
        f"/api/v1/businesses/{empty_biz}/analytics/sales/insights",
        headers=empty_headers,
    )
    assert empty_insights.status_code == 200
    assert empty_insights.json()["has_data"] is False
    assert empty_insights.json()["unusual_changes"] == []
    assert empty_insights.json()["sales_trend"]["direction"] == "insufficient_data"

    # Cross-user access to Analytics Owner's business must be blocked (404)
    cross_access = client.get(f"{base}/summary", headers=empty_headers)
    assert cross_access.status_code == 404
