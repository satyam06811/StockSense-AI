"""Phase 8 verification tests for Inventory Intelligence, ROP formula, turnover, and isolation."""

import io
from datetime import date, timedelta
from pathlib import Path
from typing import Generator

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy.schema import CreateTable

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


def _seed_sales_history(client: TestClient) -> tuple[dict, int]:
    """Create a business with 40 days of verified sales for inventory demand rates."""
    reg = register_verified_user(
        client,
        full_name="Inventory Owner",
        email="inventory@stocksense.ai",
        business_name="Smart Stock Retail",
        password="Password123",
        accept_terms=True,
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    biz_id = reg.json()["user"]["businesses"][0]["id"]
    headers = {"Authorization": f"Bearer {token}"}

    # 40-day window (2026-01-01 .. 2026-02-09)
    # SKU-LOW: 2 units every day for 40 days -> total 80 units -> avg_daily_demand = 2.0
    # SKU-OUT: 3 units every day for 40 days -> total 120 units -> avg_daily_demand = 3.0
    # SKU-EXCESS: 1 unit every day for 40 days -> total 40 units -> avg_daily_demand = 1.0
    # SKU-HEALTHY: 2 units every day for 40 days -> total 80 units -> avg_daily_demand = 2.0
    # SKU-DEAD: 2 units on day 0 only (2026-01-01) -> 0 sales in last 30 days (Jan 11..Feb 9)
    rows = []
    start = date(2026, 1, 1)
    for d in range(40):
        dt = (start + timedelta(days=d)).isoformat() + " 10:00:00"
        rows.append(
            {
                "InvoiceNo": f"INV-LOW-{d}",
                "StockCode": "SKU-LOW",
                "Description": "Low Stock Item",
                "Quantity": "2",
                "InvoiceDate": dt,
                "UnitPrice": "16.00",
                "CustomerID": "C01",
                "Country": "UK",
            }
        )
        rows.append(
            {
                "InvoiceNo": f"INV-OUT-{d}",
                "StockCode": "SKU-OUT",
                "Description": "Out of Stock Item",
                "Quantity": "3",
                "InvoiceDate": dt,
                "UnitPrice": "20.00",
                "CustomerID": "C01",
                "Country": "UK",
            }
        )
        rows.append(
            {
                "InvoiceNo": f"INV-EXC-{d}",
                "StockCode": "SKU-EXCESS",
                "Description": "Excess Stock Item",
                "Quantity": "1",
                "InvoiceDate": dt,
                "UnitPrice": "12.00",
                "CustomerID": "C01",
                "Country": "UK",
            }
        )
        rows.append(
            {
                "InvoiceNo": f"INV-HLTH-{d}",
                "StockCode": "SKU-HEALTHY",
                "Description": "Healthy Stock Item",
                "Quantity": "2",
                "InvoiceDate": dt,
                "UnitPrice": "18.00",
                "CustomerID": "C01",
                "Country": "UK",
            }
        )
    rows.append(
        {
            "InvoiceNo": "INV-DEAD-0",
            "StockCode": "SKU-DEAD",
            "Description": "Dead Stock Item",
            "Quantity": "2",
            "InvoiceDate": "2026-01-01 10:00:00",
            "UnitPrice": "25.00",
            "CustomerID": "C01",
            "Country": "UK",
        }
    )

    csv_buf = io.StringIO()
    pd.DataFrame(rows).to_csv(csv_buf, index=False)

    up = client.post(
        f"/api/v1/businesses/{biz_id}/uploads",
        headers=headers,
        files={"file": ("sales_40d.csv", csv_buf.getvalue().encode("utf-8"), "text/csv")},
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
    return headers, biz_id


def test_inventory_table_compiles_for_mysql() -> None:
    """Verify extended Phase 8 inventory table compiles cleanly for MySQL."""
    ddl = str(
        CreateTable(Base.metadata.tables["inventory"]).compile(dialect=mysql.dialect())
    )
    assert "CREATE TABLE inventory" in ddl
    assert "opening_stock" in ddl
    assert "unit_cost" in ddl
    assert "supplier_name" in ddl


def test_inventory_csv_rop_turnover_alerts_and_crud(client: TestClient) -> None:
    """Verify inventory CSV upload, ROP formula, turnover, dead stock, CRUD, and export."""
    headers, biz_id = _seed_sales_history(client)
    base = f"/api/v1/businesses/{biz_id}/inventory"

    # Empty inventory must NOT fabricate simulated stock
    empty_dash = client.get(base, headers=headers)
    assert empty_dash.status_code == 200
    assert empty_dash.json()["has_inventory"] is False
    assert empty_dash.json()["items"] == []

    # Upload Inventory CSV covering all scenarios
    inv_rows = [
        {
            "sku": "SKU-LOW",
            "product_name": "Low Stock Item",
            "opening_stock": "60",
            "current_stock": "12",
            "minimum_stock": "5",
            "lead_time_days": "4",
            "safety_stock": "6",
            "reorder_quantity": "40",
            "unit_cost": "8.00",
            "supplier_name": "Northstar Supply",
            "supplier_contact": "orders@northstar.test",
        },
        {
            "sku": "SKU-OUT",
            "product_name": "Out of Stock Item",
            "opening_stock": "120",
            "current_stock": "0",
            "minimum_stock": "10",
            "lead_time_days": "5",
            "safety_stock": "10",
            "reorder_quantity": "80",
            "unit_cost": "10.00",
            "supplier_name": "Acme Logistics",
            "supplier_contact": "supply@acme.test",
        },
        {
            "sku": "SKU-EXCESS",
            "product_name": "Excess Stock Item",
            "opening_stock": "500",
            "current_stock": "500",
            "minimum_stock": "5",
            "lead_time_days": "",  # Omitted -> assumed 7d clearly labeled!
            "safety_stock": "",
            "reorder_quantity": "",
            "unit_cost": "",  # Missing -> turnover withheld honestly!
            "supplier_name": "Global Imports",
            "supplier_contact": "",
        },
        {
            "sku": "SKU-DEAD",
            "product_name": "Dead Stock Item",
            "opening_stock": "40",
            "current_stock": "40",
            "minimum_stock": "5",
            "lead_time_days": "7",
            "safety_stock": "0",
            "reorder_quantity": "",
            "unit_cost": "12.00",
            "supplier_name": "Legacy Vendor",
            "supplier_contact": "",
        },
        {
            "sku": "SKU-HEALTHY",
            "product_name": "Healthy Stock Item",
            "opening_stock": "50",
            "current_stock": "40",
            "minimum_stock": "10",
            "lead_time_days": "5",
            "safety_stock": "5",
            "reorder_quantity": "30",
            "unit_cost": "9.00",
            "supplier_name": "Steady Supply",
            "supplier_contact": "steady@test.com",
        },
    ]
    inv_buf = io.StringIO()
    pd.DataFrame(inv_rows).to_csv(inv_buf, index=False)

    up_res = client.post(
        f"{base}/upload",
        headers=headers,
        files={"file": ("inventory_snapshot.csv", inv_buf.getvalue().encode("utf-8"), "text/csv")},
    )
    assert up_res.status_code == 201
    assert up_res.json()["created_count"] == 5

    dash_res = client.get(base, headers=headers)
    assert dash_res.status_code == 200
    dash = dash_res.json()
    assert dash["has_inventory"] is True
    assert dash["summary"]["total_tracked_skus"] == 5
    assert dash["summary"]["out_of_stock_count"] == 1
    assert dash["summary"]["low_stock_count"] == 1
    assert dash["summary"]["excess_stock_count"] == 2  # SKU-EXCESS & SKU-DEAD (>90d supply)
    assert dash["summary"]["healthy_stock_count"] == 1
    assert dash["summary"]["dead_stock_count"] == 1
    assert dash["summary"]["skus_with_assumed_lead_time"] == 1
    assert dash["summary"]["skus_with_cost_data"] == 4

    by_sku = {item["sku"]: item for item in dash["items"]}

    # Verify exact Reorder Point = Avg Daily Demand (2.0) * Lead Time (4) + Safety Stock (6) = 14
    low_item = by_sku["SKU-LOW"]
    assert low_item["avg_daily_demand"] == 2.0
    assert low_item["effective_lead_time_days"] == 4
    assert low_item["safety_stock"] == 6
    assert low_item["reorder_point"] == 14
    assert low_item["stock_status"] == "low_stock"
    assert low_item["needs_reorder"] is True
    assert low_item["recommended_reorder_qty"] >= 40
    # Turnover = (80 * 8) / (((60 + 12)/2) * 8) = 80 / 36 = 2.22
    assert low_item["inventory_turnover"] == 2.22

    # Out of stock alert & critical priority
    out_item = by_sku["SKU-OUT"]
    assert out_item["stock_status"] == "out_of_stock"
    assert out_item["reorder_priority"] == "critical"

    # Assumed lead time & missing cost handled transparently
    exc_item = by_sku["SKU-EXCESS"]
    assert exc_item["is_lead_time_assumed"] is True
    assert exc_item["effective_lead_time_days"] == 7
    assert exc_item["stock_status"] == "excess_stock"
    assert exc_item["inventory_turnover"] is None
    assert "missing" in exc_item["turnover_note"].lower()

    # Dead stock detected cleanly across 40d window with 0 sales in last 30d
    dead_item = by_sku["SKU-DEAD"]
    assert dead_item["movement_status"] == "dead_stock"

    # Manual entry + Update + Delete
    manual_res = client.post(
        f"{base}/items",
        headers=headers,
        json={
            "sku": "SKU-NEW-MANUAL",
            "product_name": "Manual Stock Product",
            "opening_stock": 30,
            "current_stock": 25,
            "minimum_stock": 5,
            "lead_time_days": 5,
            "unit_cost": "10.00",
            "supplier_name": "Direct Mfg",
        },
    )
    assert manual_res.status_code == 201
    new_inv_id = manual_res.json()["inventory_id"]

    upd_res = client.put(
        f"{base}/items/{new_inv_id}",
        headers=headers,
        json={"current_stock": 40},
    )
    assert upd_res.status_code == 200
    assert upd_res.json()["current_stock"] == 40

    del_res = client.delete(f"{base}/items/{new_inv_id}", headers=headers)
    assert del_res.status_code == 204

    # Export CSV
    exp_res = client.get(f"{base}/export", headers=headers)
    assert exp_res.status_code == 200
    assert "text/csv" in exp_res.headers["content-type"]
    assert "SKU-LOW" in exp_res.text


def test_inventory_cross_user_isolation(client: TestClient) -> None:
    """Ensure users cannot access or mutate another user's inventory."""
    headers_a, biz_a = _seed_sales_history(client)
    other = register_verified_user(
        client,
        full_name="Other Inv User",
        email="otherinv@stocksense.ai",
        business_name="Other Inv Store",
        password="Password123",
        accept_terms=True,
    ).json()
    headers_b = {"Authorization": f"Bearer {other['access_token']}"}

    assert client.get(f"/api/v1/businesses/{biz_a}/inventory", headers=headers_b).status_code == 404
    assert (
        client.post(
            f"/api/v1/businesses/{biz_a}/inventory/items",
            headers=headers_b,
            json={"sku": "HACK", "current_stock": 10},
        ).status_code
        == 404
    )
