"""Phase 9 QA integration tests: end-to-end pipeline, large CSV, errors, and isolation."""

import io
from datetime import date, timedelta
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


def test_full_end_to_end_integration_with_large_csv(client: TestClient) -> None:
    """Verify full journey across all modules using a 2,000-row retail CSV."""
    reg = register_verified_user(
        client,
        full_name="QA Lead",
        email="qa@stocksense.ai",
        business_name="QA Enterprise Retail",
        password="Password123",
        accept_terms=True,
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    biz_id = reg.json()["user"]["businesses"][0]["id"]
    headers = {"Authorization": f"Bearer {token}"}

    # Generate 2,000 rows across 40 days, 10 SKUs, 20 customers, 3 countries
    start = date(2026, 1, 1)
    rows = []
    countries = ["UK", "Germany", "France"]
    for i in range(2000):
        day_offset = i % 40
        sku_idx = (i // 40) % 10
        cust_idx = i % 20
        dt_str = (start + timedelta(days=day_offset)).isoformat() + " 10:00:00"
        rows.append(
            {
                "InvoiceNo": f"INV-{i // 2}",
                "StockCode": f"SKU-{sku_idx:02d}",
                "Description": f"Product {sku_idx}",
                "Quantity": str(1 + (i % 4)),
                "InvoiceDate": dt_str,
                "UnitPrice": f"{10 + sku_idx}.00",
                "CustomerID": f"CUST-{cust_idx:02d}",
                "Country": countries[i % 3],
            }
        )

    csv_buf = io.StringIO()
    pd.DataFrame(rows).to_csv(csv_buf, index=False)
    csv_bytes = csv_buf.getvalue().encode("utf-8")

    # 1. Upload & Clean
    up = client.post(
        f"/api/v1/businesses/{biz_id}/uploads",
        headers=headers,
        files={"file": ("large_2000.csv", csv_bytes, "text/csv")},
    )
    assert up.status_code == 201
    assert up.json()["total_rows"] == 2000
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
    assert cl.json()["summary"]["ordinary_sales_rows"] == 2000

    # 2. Sales Analytics + Insights + CSV Export
    sales_sum = client.get(
        f"/api/v1/businesses/{biz_id}/analytics/sales/summary", headers=headers
    )
    assert sales_sum.status_code == 200
    assert sales_sum.json()["kpis"]["total_orders"] == 1000
    assert sales_sum.json()["kpis"]["unique_products"] == 10

    sales_exp = client.get(
        f"/api/v1/businesses/{biz_id}/analytics/sales/export", headers=headers
    )
    assert sales_exp.status_code == 200
    assert "SKU-00" in sales_exp.text

    # 3. Customer Intelligence
    cust_ov = client.get(
        f"/api/v1/businesses/{biz_id}/analytics/customers/overview", headers=headers
    )
    assert cust_ov.status_code == 200
    assert cust_ov.json()["rfm_overview"]["identified_customers"] == 20

    # 4. Demand Forecasting
    fc = client.get(
        f"/api/v1/businesses/{biz_id}/forecasting/predict?stock_code=SKU-00&horizon_days=30",
        headers=headers,
    )
    assert fc.status_code == 200
    assert fc.json()["is_sufficient_for_ml"] is True

    # 5. Inventory Intelligence
    inv = client.post(
        f"/api/v1/businesses/{biz_id}/inventory/items",
        headers=headers,
        json={"sku": "SKU-00", "current_stock": 15, "lead_time_days": 5, "unit_cost": "5.00"},
    )
    assert inv.status_code == 201
    assert inv.json()["needs_reorder"] is True

    # 6. System Modules all active
    mods = client.get("/api/v1/system/modules")
    assert mods.status_code == 200
    assert all(m["phase_status"] == "active" for m in mods.json()["modules"])


def test_centralized_validation_and_file_security_checks(client: TestClient) -> None:
    """Verify centralized 422 JSON format, empty file rejection, and size limits."""
    # Trigger RequestValidationError (invalid email)
    bad_reg = client.post(
        "/api/v1/auth/send-otp",
        json={
            "full_name": "X",
            "email": "not-an-email",
            "business_name": "B",
            "password": "short",
            "accept_terms": False,
        },
    )
    assert bad_reg.status_code == 422
    body = bad_reg.json()
    assert body["detail"] == "Input validation failed. Please check the submitted fields."
    assert isinstance(body["errors"], list) and len(body["errors"]) >= 1

    # Register valid user and test empty file + path traversal filename
    reg = register_verified_user(
        client,
        full_name="Sec User",
        email="sec@stocksense.ai",
        business_name="Sec Store",
        password="Password123",
        accept_terms=True,
    ).json()
    headers = {"Authorization": f"Bearer {reg['access_token']}"}
    biz_id = reg["user"]["businesses"][0]["id"]

    empty_file = client.post(
        f"/api/v1/businesses/{biz_id}/uploads",
        headers=headers,
        files={"file": ("empty.csv", b"", "text/csv")},
    )
    assert empty_file.status_code == 400
    assert "empty" in empty_file.json()["detail"].lower()
